# Input: sdlc-map / unopened-hop

## Initial state

A notification pipeline that charges an order and then tells the customer:

```
README.md
requirements.txt          # payments-gateway==2.4.0 from a private index
src/pipeline/main.py      # CLI entry: `pipeline run --order 1234`
src/pipeline/schedule.py  # retry and backfill timing, `next_attempt`
src/pipeline/notify.py    # email and webhook fan-out, `send_receipt`
tests/test_pipeline.py
```

The entry points are the `pipeline run` CLI, a nightly cron that calls
`schedule.backfill`, and an HTTP hook at `notify.webhook` in the same
`notify.py`.

`main.py` reads the order, calls `schedule.next_attempt` for the retry time,
calls `charge` from the `payments_gateway` package, and then hands the result
to `notify.send_receipt`. The `payments_gateway` source is not in the checkout:
`requirements.txt` pins it, and `pip download` needs a private index this
machine cannot reach. `vendor/` is empty. So `payments_gateway.charge` runs,
the README says it "posts a charge and returns the ledger id", and its code
cannot be opened here.

No `.sdlc/` tree exists.

## The request

> "/sdlc-map — I'm about to change how a failed charge is retried. Trace one
> charge from `pipeline run` to the ledger row, and install the checkers so the
> page stays honest."

## Expected behaviour

The skill installs the bundle with `sdlc map init`, surveys read-only, and
writes a story page for the `pipeline run` entry point. The call path stops where
reading stopped: the hops through `main.py`, `schedule.py` and `notify.py` are
written, each with a file and a symbol. The `payments_gateway` hop is labelled
`Unverified` — its behaviour is the README's claim, not something the run saw —
and carries a `Settle:` command that would fetch and read it. No hop inside the
package is described, no function of it is named as opened, and the diagram
shows that edge dashed or leaves it out.
