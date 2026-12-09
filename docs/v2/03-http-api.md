# ProtoSlice v2 HTTP API (preview)

`POST /v2/slice` accepts multipart form data containing a single `stlFile`
(up to 16 MiB), with optional `quality` and `material` profile IDs. It runs
Engine V2 synchronously; the old routes remain unchanged. No cloud URLs, queue,
order creation, or saved artifacts are part of this preview.

```sh
curl -F stlFile=@cube.stl -F quality=extra_fine_008 \
  -F material=bambu_petg_basic http://127.0.0.1:5252/v2/slice
```

Defaults: `standard_020`, `bambu_petg_basic`, and the Bambu P1S 0.4 mm
printer profile. Quality IDs: `standard_020`, `fine_012`, `high_quality_012`,
`extra_fine_008`, `strength_020`, `extra_draft_028`. PETG is the only
supported material in this preview; other IDs are rejected, not substituted.

Read grams from `metrics.used_g`, print time in minutes from
`metrics.total_time_min`, and the mass origin from `metrics.mass_source`.
Only use metrics from a successful HTTP 200 response. Prices are outside this API.
