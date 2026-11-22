# Security

Report a vulnerability privately through GitHub's "Report a vulnerability" button on this repository (Security tab). Please do not open a public issue for it.

In scope: the agentoversight package, its CLI and the examples. Out of scope: the agents and gateways that write the logs.

Things worth a private report:

- A log edit, deletion or reordering that `verify-log` does not detect while the chain is intact.
- An evidence pack that `verify-pack` accepts after its content was changed.
- An out-of-scope tool call, data access or parameter that `replay` treats as in scope.
- An executed action that needed approval and is not reported, or an approval of different parameters that passes.
- An input that makes the manifest or log readers hang or use unbounded memory.

Never attach real logs, prompts, customer data or account numbers to a report. Reproduce with synthetic data.
