# Telemetry contract (MQTT topics and payloads)

This is the contract between an edge gateway and the streaming consumer. The prototype does not connect to a broker: `pipeline/asset_health/ingest/stream.py` reads from a `Broker` adapter, and the demo and the tests use the in-memory adapter fed by `simulator/plant_sim/telemetry.py`, which publishes exactly this format. An MQTT client (for example `aiomqtt` against Eclipse Mosquitto) would implement the same adapter; that adapter is not built yet.

## Topics

```
plant/<site>/<area>/<asset_id>/<signal>
```

| Segment | Example | Rule |
| --- | --- | --- |
| `site` | `KRW` | Site code from the asset register |
| `area` | `cooling-water` | Plant area, lower case with hyphens |
| `asset_id` | `P-101B` | Asset tag, `^[A-Z]{1,4}-[A-Z0-9]{1,8}$`; the site weather tag is `SITE` |
| `signal` | `vibration_rms` | One of `vibration_rms`, `bearing_temp`, `motor_current`, `discharge_pressure`, `flow`; the site tag publishes `ambient_temp` |

A subscriber uses `plant/<site>/#`. The consumer rejects a message whose topic disagrees with its payload (asset or signal), so a misrouted message cannot write into another asset.

## Payload

UTF-8 JSON, one sample per message:

```json
{"asset_id": "P-101B", "signal": "vibration_rms", "ts": "2026-10-12T02:59:57.812Z", "value": 4.53, "quality": 0}
```

| Field | Type | Rule |
| --- | --- | --- |
| `asset_id` | string | Must match the topic |
| `signal` | string | Must match the topic |
| `ts` | string | ISO 8601 with a time zone; the source time stamp, not the arrival time |
| `value` | number | Finite, in engineering units (see units below) |
| `quality` | integer | 0 good, 1 uncertain, 2 bad (OPC UA style); bad samples are dropped before scoring |

Units: vibration in mm/s RMS, temperatures in degC, current in A, discharge pressure in bar (pumps and compressors) or Pa (fans), flow in m3/h (pumps and fans) or Nm3/h (compressors). Each asset's units and instrument ranges are in its profile (`GET /api/assets/{asset_id}` returns them).

## Delivery semantics

- At-least-once: duplicates are expected; the consumer drops an exact repeat of (asset, signal, time stamp) and the lake keeps the latest ingestion on read
- Out of order: samples may arrive minutes late; the consumer waits `lateness_seconds` (600 s by default) past the newest time stamp before it closes a 30-minute window
- Late beyond that: the sample is stored, but the window it belongs to is not reprocessed, and the consumer counts it as late
- Time stamps are snapped to the one-minute sample grid; a few seconds of source jitter is expected and absorbed
- Sampling: one sample per signal per minute; gaps are allowed, and a window with less than half its samples is a data gap rather than a fault

## Batch alternative

The same readings can be posted in batches to `POST /api/ingest/batch` as `{"readings": [<payload>, ...]}` (up to 50,000 per request), which is how a historian export would backfill. The response reports what was accepted, duplicated or for an unknown asset, and how many windows each asset advanced.
