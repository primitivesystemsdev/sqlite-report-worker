# Add an invoice report to a new Typer CLI

If you already saved a report, open the original project and [check it first](template/docs/SQLITE_REPORTS_GUIDE.md#check-the-request). For `late-reports`, use [the original project’s commands](../README.md#check-the-request).

[Create Awesome Python App](https://pypi.org/project/create-awesome-python-app/0.3.3/) can add a `report` command as it creates your CLI. Save a request, close the terminal and finish just that request from a new process. The command uses the [SQLite worker and calculation from v1.0.0](https://github.com/primitivesystemsdev/sqlite-report-worker/tree/6d78b58daa409078eb16ed3fee4e5f51ae4bd0bb/invoices/template) with no extra dependencies.

## Create the app

Use Python 3.12, Git and uv in a private folder outside existing projects and uv workspaces. Start in a shell such as Bash or Zsh. Review [CLI Starter](https://github.com/Create-Python-App/cpa-templates/tree/main/templates/cli-starter) and [the add-on](template) first. This downloads the generator and uses the current or cached GitHub sources. It initializes a Git repository in a new folder.

```sh
test ! -e invoice-cli && test ! -L invoice-cli &&
CPA_COPY_HARDLINK=0 uvx --python 3.12 --with create-python-app-core==0.3.3 create-awesome-python-app@0.3.3 invoice-cli \
  --template cli-starter \
  --extend 'https://github.com/primitivesystemsdev/sqlite-report-worker?subdir=cpa' \
  --no-interactive --no-install &&
cd invoice-cli
```

To use reviewed local copies, point the generator at the local catalog too.
With just the two local source paths, version 0.3.3 still asks GitHub for
the catalog and can stop with `Failed to load template catalog`.

- Add `CPA_CATALOG_URL="file:///absolute/path/to/cpa-templates/templates.json"` before `CPA_COPY_HARDLINK=0` on the same line.
- Use `--template "file:///absolute/path/to/cpa-templates?subdir=templates/cli-starter"`.
- Use `--extend "file:///absolute/path/to/sqlite-report-worker?subdir=cpa"`.

Keep the paths quoted. uv may still need to download packages.

Stop on any error. Review the generated files. Only in the new app, install the starter dependencies and create its lockfile.

```sh
uv sync &&
uv run --locked my-cli report --help &&
uv run --locked pytest tests/test_invoice_reports.py
```

[Save and recover the sample](template/docs/SQLITE_REPORTS_GUIDE.md). The same guide is in `docs/SQLITE_REPORTS_GUIDE.md` in your new project.
