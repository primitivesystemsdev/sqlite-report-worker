# Finish an invoice report after the terminal closes

How few invoices can explain a payment of 125 cents? In this sample the invoices are for 50, 75 and 200 cents. The calculation uses each invoice at most once.

Use this for one operator on one machine with persistent disk. Run from the original project root after `uv sync`. Replace `my-cli` if you chose another command name. Use synthetic amounts only. Arguments can appear in shell history.

## Save a new request

If you already tried to save, [check the request](#check-the-request) instead. Only in a new project, create the queue once. Stop on error.

```sh
uv run --locked my-cli report init
```

For a new ID, supply the payment followed by the invoice amounts, all in cents.

```sh
uv run --locked my-cli report save november 125 50 75 200
```

Expect `pending`. Close the terminal. Keep `invoice-reports.sqlite` and any SQLite sidecars together and private. This project has its own queue, separate from `late-reports/reports.sqlite`.

## Check the request

Reopen the same project. Even if the save reply was lost, check the original ID and amounts in the same order. This never submits or calculates.

```sh
uv run --locked my-cli report check november 125 50 75 200
```

If `succeeded`, keep the answer. On an error, stop and check the project, database, input and original calculation. Don’t initialize a replacement.

Only if `pending` and no worker is running, review [the calculation](../cli_app/commands/reports/calculation.py) and finish this ID.

```sh
uv run --locked my-cli report work november 125 50 75 200
```

Check again after a lost reply. Expect `"minimumInvoices": 2` because 50 + 75 = 125. A payment with no exact match returns `null`.

Use a new ID for different work. Supply 1–100 invoices and amounts of 1–250,000 cents. Keep the calculation free of side effects. Two workers can compute the same answer.

Run `uv run --locked pytest tests/test_invoice_reports.py` for a recovery test in a temporary queue. This example uses the [MIT-licensed](../cli_app/commands/reports/LICENSE) [SQLite report worker](https://github.com/primitivesystemsdev/sqlite-report-worker/tree/6d78b58daa409078eb16ed3fee4e5f51ae4bd0bb/invoices/template).
