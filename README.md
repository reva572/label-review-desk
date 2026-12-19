# Label Review Desk

Turn uncertain text-classifier predictions into a human review queue. A reviewer can inspect the lowest-confidence predictions first, assign corrected labels and export the reviewed examples for evaluation or future training. The CLI stores progress locally in SQLite.

## Try the workflow

With Python 3.8 or later, run these commands from the repository folder:

```sh
python3 desk.py import demo.csv
python3 desk.py queue
python3 desk.py review T01 Billing
python3 desk.py queue
python3 desk.py export
python3 -m unittest -v
```

The demo contains four fictional support tickets. Two enter the queue at the default confidence cutoff of 0.70. After you correct T01 from Shipping to Billing, only T02 remains in the queue. The export writes one JSON object per reviewed example to standard output.

## Use your own predictions

Supply a CSV with id, message, prediction and confidence columns. Use a stable, unique ID per prediction and a confidence between zero and one. Identical imports are safe to repeat. Conflicting IDs abort the whole import. A saved review survives restarts and cannot be silently overwritten. Use `python3 desk.py --db another.sqlite import demo.csv` to start a separate dataset. Pass that same database option to subsequent commands.

Use `queue --cutoff 0.9` to include more tickets. The example scores are hand-written. A real classifier can be confidently wrong, so reviewing only low-confidence cases leaves some errors undiscovered.

## Inspect reviewer corrections

After trying the workflow above, run `python3 desk.py report`. It shows one reviewed ticket, one correction, and the ticket ID behind the Shipping to Billing correction. Confirm a prediction by reviewing it with its original label. It then counts as confirmed. Recurring corrections appear first, grouped by the exact predicted and reviewed label strings.

The report covers only tickets a person has reviewed. Because the queue prioritizes uncertain predictions, its correction rate can differ from the model's error rate across all tickets.

## Spot-check confident predictions

Run `python3 desk.py spot-check --limit 2` after importing the demo. On fresh data this picks T03 and T04, in random order. Both were outside the default uncertainty queue. Inspect each message and use the existing review command to save your decision, for example `python3 desk.py review T03 Shipping`.

The sample contains up to the requested number of distinct unreviewed tickets with confidence strictly above the cutoff (default 0.70). Run with the same cutoff as your queue to cover its complement. Drawing a sample leaves tickets available until you review them.
