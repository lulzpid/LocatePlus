from __future__ import annotations

import argparse
import csv
import json
import logging
import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from time import sleep
from uuid import uuid4

from bs4 import BeautifulSoup
from bs4.element import Tag
from selenium import webdriver
from selenium.common.exceptions import InvalidSessionIdException, WebDriverException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

LOGIN_URL = "https://app.locateplus.com/"
SEARCH_URL = (
    "https://app.locateplus.com/searchOptions.asp?searchType=2&searchBy=21"
    "&searchTypeOpt=Phone&searchByOpt=Residential&reportID=51"
)
INPUT_FIELDS = ("FirstName", "LastName", "StreetAddress", "State", "City")
OUTPUT_FIELDS = (
    *INPUT_FIELDS,
    "Phone",
    "MatchedName",
    "MatchedAddress",
    "HistoricalCarrier",
    "Carrier",
)
LOGGER = logging.getLogger("locateplus")


@dataclass(frozen=True)
class Credentials:
    username: str
    password: str
    login_delay: float
    form_delay: float
    security_answers: Mapping[str, str]


@dataclass(frozen=True)
class LookupRequest:
    first_name: str
    last_name: str
    street_address: str
    state: str
    city: str
    line_number: int


@dataclass(frozen=True)
class LookupResult:
    request: LookupRequest
    phone: str
    matched_name: str
    matched_address: str
    historical_carrier: str
    carrier: str

    def as_row(self) -> dict[str, str]:
        return {
            "FirstName": self.request.first_name,
            "LastName": self.request.last_name,
            "StreetAddress": self.request.street_address,
            "State": self.request.state,
            "City": self.request.city,
            "Phone": self.phone,
            "MatchedName": self.matched_name,
            "MatchedAddress": self.matched_address,
            "HistoricalCarrier": self.historical_carrier,
            "Carrier": self.carrier,
        }


def clean(value: object) -> str:
    return "" if value is None else " ".join(str(value).split())


def required_string(data: Mapping[str, object], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"Credential field {key} must be a non-empty string")
    return value


def non_negative_seconds(data: Mapping[str, object], key: str) -> float:
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, str | int | float):
        raise ValueError(f"Credential field {key} must be a number")
    seconds = float(value)
    if seconds < 0:
        raise ValueError(f"Credential field {key} must not be negative")
    return seconds


def load_credentials(path: Path) -> Credentials:
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError("Credentials must be a JSON object")

    raw_answers = data.get("SECURITY_ANSWERS")
    if not isinstance(raw_answers, dict) or not raw_answers:
        raise ValueError("SECURITY_ANSWERS must be a non-empty JSON object")
    answers: dict[str, str] = {}
    for question, answer in raw_answers.items():
        if not isinstance(question, str) or not isinstance(answer, str) or not answer:
            raise ValueError(
                "SECURITY_ANSWERS keys and values must be non-empty strings"
            )
        answers[question] = answer

    return Credentials(
        username=required_string(data, "USERNAME"),
        password=required_string(data, "PASSWORD"),
        login_delay=non_negative_seconds(data, "LAZY_LOGIN"),
        form_delay=non_negative_seconds(data, "LAZY_FORM"),
        security_answers=answers,
    )


def read_requests(path: Path) -> list[LookupRequest]:
    requests: list[LookupRequest] = []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="|", skipinitialspace=True)
        reader.fieldnames = [clean(name) for name in reader.fieldnames or []]
        missing_fields = [
            field for field in INPUT_FIELDS if field not in reader.fieldnames
        ]
        if missing_fields:
            raise ValueError(f"Missing CSV columns: {', '.join(missing_fields)}")

        for row in reader:
            if not any(clean(value) for value in row.values()):
                continue
            request = LookupRequest(
                first_name=clean(row.get("FirstName")),
                last_name=clean(row.get("LastName")),
                street_address=clean(row.get("StreetAddress")),
                state=clean(row.get("State")),
                city=clean(row.get("City")),
                line_number=reader.line_num,
            )
            empty_fields = [
                field
                for field, value in zip(
                    INPUT_FIELDS,
                    (
                        request.first_name,
                        request.last_name,
                        request.street_address,
                        request.state,
                        request.city,
                    ),
                    strict=True,
                )
                if not value
            ]
            if empty_fields:
                raise ValueError(
                    f"CSV row {reader.line_num} has empty columns: {', '.join(empty_fields)}"
                )
            requests.append(request)
    return requests


def find_security_answer(page_text: str, answers: Mapping[str, str]) -> str:
    normalized_page = page_text.casefold()
    for question, answer in answers.items():
        if question.casefold() in normalized_page:
            return answer
    raise ValueError("No configured security answer matches the page")


def create_driver() -> WebDriver:
    key = os.environ.get("UNDETECT_KEY")
    if not key:
        raise RuntimeError("UNDETECT_KEY must be set")

    launch_options: dict[str, object] = {
        "UNDETECT_KEY": key,
        "UD_WEBDRIVER": True,
        "UD_WEBDRIVER_W3C": True,
        "UD_AUTO_CLOSE": True,
        "UD_REFERENCE_ID": f"locateplus-{uuid4()}",
    }
    proxy = os.environ.get("LOCATEPLUS_PROXY")
    if proxy:
        launch_options["UD_PROXY_SERVER"] = proxy
        launch_options["UD_RESOLVE_ALL"] = True

    options = Options()
    options.set_capability("undetect:env", launch_options)
    cluster = os.environ.get("UNDETECT_URL", "http://localhost:9706").rstrip("/")
    return webdriver.Remote(command_executor=f"{cluster}/launch", options=options)


def login(driver: WebDriver, credentials: Credentials, timeout: float) -> None:
    wait = WebDriverWait(driver, timeout)
    driver.get(LOGIN_URL)
    sleep(credentials.login_delay)

    wait.until(EC.element_to_be_clickable((By.NAME, "username"))).send_keys(
        credentials.username
    )
    sleep(credentials.form_delay)
    driver.find_element(By.NAME, "password").send_keys(credentials.password)
    driver.find_element(By.NAME, "approve").click()
    driver.find_element(By.NAME, "submit").click()

    answer_box = wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, "input[required]"))
    )
    page_text = driver.find_element(By.TAG_NAME, "body").text
    sleep(credentials.form_delay)
    answer_box.send_keys(find_security_answer(page_text, credentials.security_answers))
    driver.find_element(By.NAME, "submit").click()
    sleep(credentials.login_delay)


def selected_text(soup: BeautifulSoup, selector: str) -> str:
    element = soup.select_one(selector)
    return clean(element.get_text(" ", strip=True)) if element else ""


def carrier_details(soup: BeautifulSoup) -> tuple[str, str]:
    historical_carrier = ""
    current_carrier = ""
    for cell in soup.select("td.content.phoneResultsCarierData"):
        container = cell.find_next("div", class_="carrierContact")
        if not isinstance(container, Tag):
            continue
        list_element = container.find("ul")
        value = clean(list_element.get_text(" ", strip=True)) if list_element else ""
        if "Historical Carrier" in cell.get_text():
            historical_carrier = value
        else:
            current_carrier = value
    return historical_carrier, current_carrier


def lookup(
    driver: WebDriver,
    request: LookupRequest,
    form_delay: float,
    timeout: float,
) -> LookupResult:
    wait = WebDriverWait(driver, timeout)
    driver.get(SEARCH_URL)

    wait.until(EC.element_to_be_clickable((By.NAME, "firstname"))).send_keys(
        request.first_name
    )
    sleep(form_delay)
    driver.find_element(By.NAME, "lastname").send_keys(request.last_name)
    sleep(form_delay)
    driver.find_element(By.NAME, "address").send_keys(request.street_address)
    Select(driver.find_element(By.NAME, "state")).select_by_value(request.state)
    sleep(form_delay)
    Select(driver.find_element(By.NAME, "city")).select_by_value(request.city.upper())

    checkbox = wait.until(EC.element_to_be_clickable((By.ID, "chkGLB")))
    if not checkbox.is_selected():
        checkbox.click()
    wait.until(EC.element_to_be_clickable((By.ID, "Submit"))).click()
    wait.until(EC.presence_of_element_located((By.ID, "phoneResltsPhoneNumber")))

    soup = BeautifulSoup(driver.page_source, "html5lib")
    historical_carrier, current_carrier = carrier_details(soup)
    return LookupResult(
        request=request,
        phone=selected_text(soup, "span#phoneResltsPhoneNumber"),
        matched_name=selected_text(soup, "a#Person_linked_href_search_1"),
        matched_address=selected_text(soup, "div#mapped_address_data_1"),
        historical_carrier=historical_carrier,
        carrier=current_carrier,
    )


def process_requests(
    driver: WebDriver,
    requests: Sequence[LookupRequest],
    credentials: Credentials,
    timeout: float,
    output_path: Path,
    error_path: Path,
) -> int:
    failures = 0
    with (
        output_path.open("w", encoding="utf-8", newline="") as output_file,
        error_path.open("w", encoding="utf-8", newline="") as error_file,
    ):
        writer = csv.DictWriter(output_file, fieldnames=OUTPUT_FIELDS)
        error_writer = csv.DictWriter(
            error_file, fieldnames=[*INPUT_FIELDS, "LineNumber", "Error"]
        )
        writer.writeheader()
        error_writer.writeheader()

        for request in requests:
            try:
                result = lookup(driver, request, credentials.form_delay, timeout)
            except InvalidSessionIdException:
                raise
            except (WebDriverException, ValueError) as error:
                failures += 1
                LOGGER.error("CSV row %d failed: %s", request.line_number, error)
                error_writer.writerow(
                    {
                        "FirstName": request.first_name,
                        "LastName": request.last_name,
                        "StreetAddress": request.street_address,
                        "State": request.state,
                        "City": request.city,
                        "LineNumber": str(request.line_number),
                        "Error": str(error),
                    }
                )
                error_file.flush()
            else:
                writer.writerow(result.as_row())
                output_file.flush()
                LOGGER.info("CSV row %d completed", request.line_number)
    return failures


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run residential LocatePlus phone lookups from a pipe-delimited CSV."
    )
    parser.add_argument("--credentials", type=Path, default=Path("login_details.txt"))
    parser.add_argument("--input", type=Path, default=Path("LocatePlus.csv"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--errors", type=Path, default=Path("LocatePlus_errors.csv"))
    parser.add_argument("--timeout", type=float, default=60.0)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    try:
        credentials = load_credentials(args.credentials)
        requests = read_requests(args.input)
        if not requests:
            raise ValueError("The input CSV contains no lookup rows")
        driver = create_driver()
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"error: {error}\n")

    output_path = args.output or Path(f"locateplus-{datetime.now():%Y%m%d-%H%M%S}.csv")
    try:
        login(driver, credentials, args.timeout)
        failures = process_requests(
            driver,
            requests,
            credentials,
            args.timeout,
            output_path,
            args.errors,
        )
    finally:
        driver.quit()

    LOGGER.info("Results written to %s", output_path)
    if failures:
        LOGGER.error(
            "%d lookup(s) failed; details written to %s", failures, args.errors
        )
        return 1
    LOGGER.info("All %d lookup(s) completed", len(requests))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
