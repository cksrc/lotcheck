# Step 1 findings: chassis box and recall queries

Date: 28 Dec 2026, overnight run. No chassis or recall code was changed.

## Three saved sheets: what the chassis box prints

The sheets are the saved images under `web/reports/sheets/`. Licence plates are not copied here.

| Saved sheet | Lot | Chassis box label | Exactly what the box prints | Page masked chassis |
|---|---|---|---|---|
| USS Nagoya, Harrier Elegance G's | `01a2acae-bdc2-75fe-9ff1-d802fc8477a4` | 車台No | `0099953` | `ZSU60W-00***53` |
| CAA Chubu, Harrier Elegance, grade R | `01a2afe3-f678-7ee0-a66e-44a252de12f9` | 車台番号 | `0030108` | `ZSU60W-00***08` |
| TAA, Harrier Premium | `01a2afe3-f934-7623-bf4b-3d79358bf4e1` | 車台番号 | `ZSU60-0177065` | `ZSU60W-01***65` |

Two more saved sheets, not in the three above:

- USS Kyushu Elegance prints `車台No. 0106992`. Page mask `ZSU60W-01***92`.
- Another auction sheet prints `ZSU60-0115684`. Page mask `ZSU60W-01***84`.

On every saved Harrier sheet the type box prints `DBA-ZSU60W`. The banzai24 page prefix is `ZSU60W`. Some sheets print only the seven digits. Some print the short prefix `ZSU60` plus the digits. None of these five sheets print `ZSU60W`.

## Recall queries

Raw request and response files are in `design/trials/step1-recall/`. Toyota's result form uses `FRAME_DIV` (max 6) and `FRAME_NO` (max 7).

| Trial | Query | What Toyota printed |
|---|---|---|
| Made-up number | `ZSU60W-9999999` | Named `【ZSU60W-9999999】`. Said the car is not a recall target and need not come in for repair. |
| Harrier, short prefix | `ZSU60-0099953` | Named `【ZSU60-0099953】`. Same "not a target" sentence. |
| Harrier, page prefix | `ZSU60W-0099953` | Named `【ZSU60W-0099953】`. Same "not a target" sentence. |
| Number inside a published range | `ZSU60W-0030108` | Named `【ZSU60W-0030108】`. Same "not a target" sentence. |

The published range used for the last trial is Toyota's front-door glass repair: Harrier `DBA-ZSU60W`, chassis `ZSU60-0001011` to `ZSU60-0198122`. `0030108` sits inside that range. The chassis search still answered "not a target".

Both the short prefix and the page prefix were accepted. The page echoed whichever prefix was sent. A made-up number got the same clean sentence as a real Harrier. So "not a target" on this page does not prove the number is a real car, and it did not surface the published glass-repair range.

## Code left unchanged

`_filled_recall` still sends the page prefix cut to six characters, so `ZSU60W` plus the seven digits. `_pair_chassis` still builds the number from the page prefix and the sheet digits. This step only recorded the sheets and the four responses.
