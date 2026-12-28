# Host trials for Full check items 1 to 4, 10 and 13

Date: 28 Dec 2026, overnight run. One request per host. These hosts are not built into the app tonight. Raw request and response files are in the folders beside this note. The JEVIC request file does not store the chassis number.

| Host | Item | Status | What the saved response shows |
|---|---|---|---|
| `www.mlit.go.jp` | 1 and 2 | 200 | The recall portal page loads. This one request was the home page, not a model search. |
| `www.jars.gr.jp` | 4 | 200 | The recycling home page loads and has a form. This request did not run a chassis search. |
| `vinroku.jp` | 10 | 200 | The decoder home page loads, with a form and chassis wording. This request did not decode a number. `oliac.com` was not called. |
| `ecert.jenesis-it.com` | 13 | 400 | JSON body, code 900001, unable to locate any records. That matches the earlier hand test for a car JEVIC did not inspect. |

No source above was added to the app.
