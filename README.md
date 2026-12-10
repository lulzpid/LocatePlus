# LocatePlus

Automate residential LocatePlus phone lookups from CSV with Selenium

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
