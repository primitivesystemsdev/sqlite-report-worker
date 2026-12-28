# Run a Python background worker on SQLite

A customer closes the tab before a report finishes. Can you recover the request and run exactly that report after the app exits?

This [pytemplate-uv](https://github.com/yuxuzi/pytemplate-uv) pack gives you a Python CLI, a local SQLite queue and a separate worker command. The sample asks how few invoices can explain a payment of 125 cents. The three invoices are for 50, 75 and 200 cents.

Use this for a single operator on one machine with persistent disk. Keep short work inline if losing it is acceptable. Use a shared queue if callers and workers run on different machines.

If you already tried to save November, reopen the original project and skip to [check the request](#check-the-request). Another copy can contain a different job with the same ID.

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

## Source

The [invoice worker](https://github.com/primitivesystemsdev/examples/tree/1b99300944e97a74850610df1ab8c9f8e0cfde5c/python/first_worker/app_jobs) from Primitive Systems supplies the SQLite queue and calculation. The CLI adds a local input check and targeted pickup. No account or hosted service is involved.

The [MIT license](LICENSE) covers this pack and its generated invoice example.

To verify a reviewed checkout of this pack, run `uvx pytemplate-uv@3.8.2 pack check ./sqlite-report-worker --lifecycle` from its parent directory. This renders a temporary project and runs its tests. From that same parent directory you can use `--template ./sqlite-report-worker` in place of both `--template` and `--template-ref` above.
