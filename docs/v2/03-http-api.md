# ProtoSlice v2 HTTP API (preview)

`POST /v2/` accepts one input: multipart `stlFile` (an STL up to 16 MiB)
or `gcsLink` (a V4 signed URL from the production or staging Prototisk GCS
`user_files/` path). A link can be sent in URL-encoded form data, as in the
legacy client, or multipart. It is fetched directly by ProtoSlice without
following redirects. The legacy URLs and the `/v2/slice` alias remain valid.

```sh
curl -F stlFile=@cube.stl -F quality=extra_fine_008 \
  -F material=bambu_petg_basic http://127.0.0.1:5252/v2/

curl --data-urlencode "gcsLink=$SIGNED_URL" --data-urlencode quality=extra_fine_008 \
  --data-urlencode material=bambu_petg_basic http://127.0.0.1:5252/v2/
```

The service rejects a malformed or unapproved signed URL with HTTP 400, an
oversize model with 413, a GCS download failure with 502, or a timeout with 504.
It does not include signed URLs in error responses. Both inputs produce the
same V2 JSON response, with no queue, order creation, or saved artifacts.

Defaults: `standard_020`, `bambu_petg_basic`, and the Bambu P1S 0.4 mm
printer profile. Quality IDs: `standard_020`, `fine_012`, `high_quality_012`,
`extra_fine_008`, `strength_020`, `extra_draft_028`. PETG is the only
supported material in this preview; other IDs are rejected, not substituted.

Read grams from `metrics.used_g`, print time in minutes from
`metrics.total_time_min`, and the mass origin from `metrics.mass_source`.
Only use metrics from a successful HTTP 200 response. Prices are outside this API.
