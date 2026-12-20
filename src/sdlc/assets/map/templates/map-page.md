# {{SYSTEM NAME}}

## In one paragraph

{{What this system is for, in time order, and what a reader should be able to predict after this page. One paragraph — the only prose on the page.}}

## How it works

### The shape

- {{Directory or package, and the one responsibility it owns. Five or six entries; not all of them — the ones a change touches.}}

### The boundaries

- {{Where the system crosses itself, and the rule about crossing it. Name the thing that enforces the rule — a lint config, a type, a constructor, a test — or write "nothing enforces it" and put it under Unverified.}}

### The call paths

- {{Entry point, one line each, linking to the story page that traces it. An entry point with no story belongs in the dead code list, not here.}}

### The invariants

| Invariant | What enforces it | Where |
| --- | --- | --- |
| {{a rule that must stay true}} | {{the lint rule, type, assertion or test}} | {{file and symbol}} |

### The dead code

- {{What is abandoned, deprecated, unreferenced, or in no repository — and how you know.}}

## Diagram

```mermaid
flowchart LR
    A(["{{an entry point}}"]) --> B["{{the boundary it crosses}}"]
    B --> C(["{{what comes out}}"])
```

## Where it lives

| What | Repository | Path |
| --- | --- | --- |
| {{the part}} | {{project}} | `{{path/to/file}}` |

## What breaks if you change it

| Change | What happens | How you would find out |
| --- | --- | --- |
| {{edit}} | {{effect}} | {{the test, the log line, the symptom}} |

## Unverified

- **{{the claim you could not settle.}}** Settle: `{{the command}}`.
