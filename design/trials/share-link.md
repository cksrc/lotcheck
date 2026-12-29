# Share link trial

## A real share link, 29 December 2026

One request to banzai24, signed in, redirects not followed. The link came from the owner.

- Request: `GET https://banzai24.com/en/car/share/01a2ac82-e001-712b-b8d4-4d1d50dece27`
- Status: 200
- Location: none. The final URL is the share URL itself.
- The page is a full car page: Toyota Harrier, PHEV Z 4WD, lot 12210, TAA Yokohama, 26.12.2026.
- Car id in the page data: `01a2a5d0-eb98-73d9-97ca-38e10cca76e1`, country `JP`.
- Saved page: `tests/recorded/share.html`

### The mapping

The share id is not the car id, and there is no redirect. The share page shows the car directly. Its page data has an entry `lot-share-<share id>` that points to the car, with the car's own `id` and `countryISO`. No normal car address is written on the page.

The car's normal address is therefore `/<language>/car/<countryISO>/<id>`, here `https://banzai24.com/en/car/JP/01a2a5d0-eb98-73d9-97ca-38e10cca76e1`.

The paste bar reads the share page once, takes the car from that entry, and opens the report with the car's normal address.

## Earlier request: a car id used as a share id

One request, signed in, redirects not followed.

- Request: `GET https://banzai24.com/en/car/share/01a29d07-7f65-7a62-9357-1eac9bfd912e`
- The id is the lot id of a sold Toyota Aqua, from `tests/recorded/history-aqua-1.html`.
- Status: 302
- Location: `/en?accessNotice=notFound&accessTarget=<the encoded share path>`
- No car page and no car id came back.

A car's own id does not work as a share id. This fits the mapping above: the two ids are separate.
