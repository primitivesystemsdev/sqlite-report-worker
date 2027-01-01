# Run a Python background worker on SQLite

A customer closes the tab before a report finishes. Can you recover the request and run exactly that report after the app exits?

**Already have a FastAPI app?** [Run one customer's invoice match after a lost 202](fastapi-app/README.md) or [try your own sales total with refunds](fastapi-app/README.md#try-a-sales-total-with-refunds). Give the app its own queue and [save a batch from your invoice table](fastapi-app/README.md#use-invoices-from-your-app).

**Starting a Typer CLI?** [Add a report command to CLI Starter](cpa/README.md) with Create Awesome Python App. If you used `my-cli report save`, [check that request in the original CLI project](cpa/template/docs/SQLITE_REPORTS_GUIDE.md#check-the-request).

This [pytemplate-uv](https://github.com/yuxuzi/pytemplate-uv) pack gives you a Python CLI, a local SQLite queue and a separate worker command. The sample asks how few invoices can explain a payment of 125 cents. The three invoices are for 50, 75 and 200 cents.

Use this for a single operator on one machine with persistent disk. Keep short work inline if losing it is acceptable. Use a shared queue if callers and workers run on different machines.

If you already tried to save November, reopen the original project and skip to [check the request](#check-the-request). Another copy can contain a different job with the same ID. If you changed the sample, [check against the original input](#if-you-edited-or-lost-samplejson).

## Try it in a new folder

You need [uv](https://docs.astral.sh/uv/), Git and Python 3.11 or later. Review [the template](invoices/template) first. This downloads the generator and the tagged pack. The generated app uses only the Python standard library.

```sh
uvx pytemplate-uv@3.8.2 create late-reports -p invoices --template gh:primitivesystemsdev/sqlite-report-worker --template-ref v1.0.0 -y &&
cd late-reports &&
uv run python -m unittest discover -s tests
```

## Save a report

For a new project, initialize the queue once and save a request. Stop on any error. If the queue already exists, go straight to `check`.

```sh
uv run python -m late_reports init &&
uv run python -m late_reports save november sample.json
```

## Check the request

Close the terminal, reopen the same project and check the request. Stop on error. If it succeeded, keep the answer and skip the worker.

```sh
uv run python -m late_reports check november sample.json
```

Only if it is pending and no worker is running, review `late_reports/calculation.py` and run the worker.

```sh
uv run python -m late_reports work november sample.json &&
uv run python -m late_reports check november sample.json
```

Expect `"minimumInvoices": 2`. A missing reply calls for another `check` with the original ID and input. Never initialize a replacement database to recover a request.

## Check readiness from a shell script

The generated `check` command exits successfully for both pending and finished reports.
If a script needs to wait for an answer, save [report_status.py](shell-status/report_status.py)
beside `sample.json` in the **original** `late-reports` project from the steps above.
It uses the generated package name `late_reports`. Review the script first.
uv installs Cyclopts 5.3.0 in a separate script environment.

```sh
uv run report_status.py november sample.json
```

| Exit code | Meaning | Next step |
| --- | --- | --- |
| 0 | Ready, including a completed search with no exact match | Use the answer. |
| 3 | Pending | Check again later. If you run the worker yourself, follow [the worker steps](#check-the-request). |
| Any other code | No confirmed answer | Stop. Check the original files, request and environment. |

For the sample, expect `pending` before the worker runs and `ready: minimumInvoices=2`
afterward. The command only checks. It never creates a queue, submits a request or runs work.
A single [Cyclopts return object](https://github.com/BrianPugh/cyclopts/blob/7c25873c56eb3c9c0d56cd6df4042065405d7b3c/docs/source/packaging.rst#custom-return-code-protocol)
controls both the message and the exit code, so a script can branch without parsing text.

## If you edited or lost sample.json

Only for the [original sample](invoices/template/sample.json), run this in the same `late-reports` project. It creates a separate input file and checks the saved request. It won't overwrite either file or start a worker.

```sh
uv run python -c 'import json
with open("november-original.json", "x", encoding="utf-8") as f:
    json.dump({"payment": 125, "invoices": [50, 75, 200]}, f)' &&
uv run python -m late_reports check november november-original.json
```

If you already created `november-original.json` here, run only the last line. Stop on error or `succeeded`. For `pending`, follow [the worker steps](#check-the-request) with `november-original.json` in place of `sample.json`. For your own batch, use your original input from a backup.

## When would this need another machine?

Keep this sample on SQLite. If a report needs to finish while your machine is off, first [compare the saved answer with a TypeScript job](https://github.com/primitivesystemsdev/examples/blob/9a84d494dfd241a8f66632060df6c1e928c99caa/examples/fastapi-match/WORKER.md). Both checks run offline. If you recovered the original sample above, use `november-original.json` instead of `sample.json` in the check. You can also time a 100-invoice batch without opening your queue.

## Source

The [invoice worker](https://github.com/primitivesystemsdev/examples/tree/1b99300944e97a74850610df1ab8c9f8e0cfde5c/python/first_worker/app_jobs) from Primitive Systems supplies the SQLite queue and calculation. The CLI adds a local input check and targeted pickup. No account or hosted service is involved.

The [MIT license](LICENSE) covers this pack and its generated invoice example.

To verify a reviewed checkout of this pack, run `uvx pytemplate-uv@3.8.2 pack check ./sqlite-report-worker --lifecycle` from its parent directory. This renders a temporary project and runs its tests. From that same parent directory you can use `--template ./sqlite-report-worker` in place of both `--template` and `--template-ref` above.
