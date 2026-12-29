# Photo trial, 30 December 2026

Question: can the model see repaired or repainted panels in the auction photos, without the auction sheet?

This is a trial. The app does not use it.

## Fixed before the first model call

- 40 past cars: 20 with W2, W3 or XX on named panels, 20 clean with grade 4.5 or 5 on the sheet. `cars.json` holds the marks, the grades and the split.
- Two photos per car, opposite corners, 1024x768. Together they show every outside panel.
- The marks were read from each sheet by eye, not by the app.
- A marked panel counts as found only when the answer names that panel on the correct side.
- A clean car counts as a false alarm when the answer names any panel.
- Pass: at least half of the marked panels found, and at most one clean car in five with a false alarm.
- The result is read on HOLD. TUNE is only for writing the sharper prompt.

## Limits

- The app sends up to six photos. This trial sends two.
- Most marks are on the left side of the car, and the clean cars are newer.
- The photos are not in the repository, because some show a number plate.

## Result: both prompts fail

| Prompt | Half | Marked panels found | Clean cars flagged | Result |
|---|---|---|---|---|
| current | HOLD | 0 of 20 | 0 of 10 | fail |
| sharper | HOLD | 0 of 20 | 0 of 10 | fail |
| current | TUNE | 0 of 27 | 0 of 10 | fail |
| sharper | TUNE | 0 of 27 | 1 of 10 | fail |

The current prompt named no panel on any of the 40 cars.

The sharper prompt gives each panel a suspicion from 0 to 10 and names those with 5 or more. Its numbers do not separate marked cars from clean ones. On HOLD, a cutoff of 4 finds 0 of 20 marks and flags 3 of 10 clean cars. A cutoff of 3 finds 4 of 20 and flags all 10. The cutoff was not changed after HOLD was seen.

The sharper prompt was written after the TUNE answers of the current prompt, run once on TUNE, left as it was, and run once on HOLD.

A clean photo answer is therefore no evidence that a car has no repaired panels.
