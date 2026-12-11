# LocatePlus

<p align="center">
  <img src="assets/locateplus-logo.png" alt="LocatePlus" width="280">
</p>

Automate residential LocatePlus phone lookups from CSV with Selenium.

## What is LocatePlus?

LocatePlus is a person lookup service. Depending on the selected report and account access,
it can provide:

- **Identity:** subject name, name variations and AKAs, partial SSN, SSN state and year-range of issuance with warning flags, date of birth, age, gender, and LexID.
- **Contact details:** email addresses, phone numbers, phone type, phone carrier, and carrier location.
- **Addresses:** address history, address dates, county, ZIP code, and address-type flags for hotels/motels, home health care facilities, and PO boxes.
- **Relationships and associations:** household members, neighbors, potential relatives with degree of relation, business associates, person associates, and other associates.
- **Employment locator:** employer, job title, and confidence rating.
- **Possible education:** school type, graduation year, and student status.
- **Voter registration:** party, race, registration date, last-vote date, and active status.
- **Driver licenses:** height, weight, hair color, eye color, and issue/expiry dates.
- **Professional licenses:** licensing board, license type and number, status, and dates.
- **Health care records:** health care provider records and sanctions, including sanction reason, type, and date.
- **Other licenses:** pilot licenses and sport licenses.
- **Real property:** parcel number, recording date, book/page, sale price, assessed and market values, owners, and deed/assessment type.
- **Vehicles and vessels:** motor vehicle registrations with VIN, vehicle class, registration and expiry dates, and decal; boats; and aircraft.
- **Bankruptcy:** chapter, case number, court, trustee, attorney, and discharge status.
- **Judgments and liens:** amount, filing number, dates, and lien type.
- **UCC liens:** secured party, collateral, and filing history.
- **Notice of defaults.**
- **Fictitious business names:** DBA filing number, jurisdiction, and contact/owner.
- **Address census data:** median age, income, home value, and education.
- **Source-document citations.**

This list describes LocatePlus report coverage. The current script automates residential phone
lookups and exports only the fields documented in `locateplus.py`.

## Install

Requires Python 3.12+, a running Undetect cluster, and the Python dependencies:

```bash
python3 -m pip install beautifulsoup4 html5lib selenium
```

Set `UNDETECT_KEY` to the Undetect license key. The cluster defaults to
`http://localhost:9706`; override it with `UNDETECT_URL`. Set `LOCATEPLUS_PROXY`
to route the browser through a proxy and resolve its geolocation.

## Usage

Create an ignored `login_details.txt` file:

```json
{
  "USERNAME": "your username",
  "PASSWORD": "your password",
  "LAZY_LOGIN": 3,
  "LAZY_FORM": 0.5,
  "SECURITY_ANSWERS": {
    "security question text or substring": "your answer"
  }
}
```

Provide a pipe-delimited `LocatePlus.csv` with these columns:

```text
FirstName|LastName|StreetAddress|State|City
```

Run the lookups:

```bash
python3 locateplus.py
```

Use `--credentials`, `--input`, `--output`, `--errors`, and `--timeout` to override
the defaults. Results are written to a timestamped CSV with a header. Per-record
failures go to `LocatePlus_errors.csv` without stopping the remaining records.
The process exits nonzero if any lookup fails.

## License

[PolyForm Noncommercial License 1.0.0](LICENSE.md)
