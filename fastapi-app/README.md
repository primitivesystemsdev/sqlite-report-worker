# Run one FastAPI report after a lost 202

Two customers ask for `november` with the same invoice amounts. One loses the reply.
Can you finish just that customer's report, even though the other request arrived first?

Use this for new reports on one machine with persistent disk and one worker.
The FastAPI package below uses the same SQLite queue code and calculation as the
[v1.0.0 template](https://github.com/primitivesystemsdev/sqlite-report-worker/tree/v1.0.0/invoices/template).
You can skip generating the CLI.

**Give the web app its own database.** The CLI uses owner `1`. Sharing its `reports.sqlite`
could give a web user with that ID access to the operator's reports. For a report already
saved by the CLI, [check the original CLI request](../README.md#check-the-request).

## Lose the reply on purpose

In a new private folder outside your app, save [first_post.py](first_post.py) (Download raw file) and
[the 0.0.6 wheel](https://github.com/primitivesystemsdev/examples/releases/download/python-worker-9da909ef/primitive_fastapi_forecast_demo-0.0.6-py3-none-any.whl).
Review the test and [source](https://github.com/primitivesystemsdev/examples/tree/9da909eff68867b515793ddbb643481c81f77ea4/python/first_worker/app_jobs).
Use Bash or Zsh, shasum and Python 3.11+ with SQLite. The first command checks the wheel and
generates an editable package. The last line runs the test in your FastAPI environment
with Pydantic 2 and HTTPX. If you don’t have those installed, use the uv option below.

```sh
wheel=primitive_fastapi_forecast_demo-0.0.6-py3-none-any.whl
printf '%s  %s\n' 'ff016110e9b5cfc81028df3cd34ffe933176915365d52c9565eb5b7421f7c0d5' "$wheel" |
  shasum -a 256 -c - &&
  env -u PYTHONHOME PYTHONPATH="./$wheel" python3 -BPS -c 'from first_worker.scaffold import main; main()' report_jobs --app-jobs &&
  python3 -B first_post.py
```

With uv, replace only the final `python3 -B first_post.py` line above with this command.
It downloads the test dependencies into an isolated environment. If you’ve already
generated `report_jobs/`, run just this command from the same folder.

```sh
uv run --no-project --isolated --with fastapi==0.168.3 --with httpx==0.29.0 --with starlette==1.11.2 python -B first_post.py
```

Owner 2 submits first. The sender for owner 1 exits after a 202 without passing back the receipt.
Owner 3 gets 404. Owner 1 recovers the pending request with a GET. A separate worker
runs just that report. Look for `{"minimumInvoices": 2}`, owner 2 still pending and `OK`.
The test uses a temporary database and opens no port.

## Connect your app

Check that the name `report_jobs` is unused. Copy only `report_jobs/` into the app's import root.
Leave the test identities behind. Follow [the generated setup](https://github.com/primitivesystemsdev/examples/blob/9da909eff68867b515793ddbb643481c81f77ea4/python/first_worker/app_jobs/README.md#connect-your-existing-app)
to initialize a private queue once. Skip initialization for an existing web queue.
Give the app and worker the same absolute `REPORT_DB` path.

```python
import os
from report_jobs.routes import reports

app.include_router(reports(os.environ["REPORT_DB"], current_owner, approved), prefix="/api")
```

Have `current_owner` check access on every request and return a stable positive integer or UUID from the authenticated session.
Return `True` from `approved(owner, key, revision, batch)` only for an exact match in your server's approval records. Accepted work can run after approval is removed.

Save a fresh ID before POST. For the sample, POST `{"payment":125,"invoices":[50,75,200]}`
to `/api/reports/november`. A 202 means the request was saved. If the reply is lost,
GET the same URL as the same owner. Match the ID, revision and input digest to the original approval.
Stop on a missing or mismatched receipt. Never resubmit or initialize another queue to recover it.

## Use invoices from your app

In the test, one invoice changes from 200 cents to 125 cents after the POST.
Now one invoice covers the payment. The saved report still needs two.

[`invoice_batch` in the test](first_post.py) reads one owner's invoices for one
month in invoice ID order. Adapt the query to your schema. Use the authenticated
owner, a unique sort key and integer cents. The query asks for 101 rows so it
can reject an oversized batch instead of silently dropping invoices.

Before POST, store the exact ordered batch with the owner, fresh request ID
and approved calculation revision in your app's approval record. Send that
batch as the JSON body. If you lose the reply, use the stored batch to check
the receipt's `inputSha256` after checking the owner, ID and revision.

```python
import hashlib
from report_jobs.jobs import encode

expected = hashlib.sha256(encode(stored_batch).encode()).hexdigest()
if receipt["inputSha256"] != expected:
    raise ValueError("Check the original approval before running this report.")
```

For corrected amounts, get a new approval and use a fresh ID.

## Choose which report runs

For one specific request, follow `run_approved` in [first_post.py](first_post.py) in a trusted worker process.
Use the owner and ID from the selected approval. The two receipts in this example look identical.
Check the worker's revision and the owner's pending receipt against the approved ID, revision and input digest
before calling `jobs.work_request(owner, key)`. If it returns false or raises, stop and check the original receipt.
GET the same URL again as that owner and verify the result.

For ordinary queue processing, `python3 -EBS -m report_jobs work "$REPORT_DB"` takes the oldest
pending request for this revision across all owners. Here it would run owner 2's report first.
Use only one worker at a time.
