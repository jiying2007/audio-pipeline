# Public API Contract

## Current compatibility line

`audio-pipeline` 2.x is the current public C API/ABI compatibility line. The installed headers under `include/audio_pipeline/` and their exported symbols are the supported public surface. Incompatible public symbol or structure changes require the next major version; parallel compatibility aliases are not part of the current line.

Historical release notes describe superseded APIs only as history and are not compatibility promises. Retired public names remain forbidden by the repository API/ABI contract so they cannot be reintroduced accidentally.

New extensible control/diagnostic structures use `struct_size`, `api_version` and reserved fields. Callers initialize them with the current API version constant documented by the owning header.

## Frame and sample contract

High-level pipeline:

- fixed frame duration: **10 ms**;
- capture: 1 or 2 channel interleaved S16, within the compiled mic envelope;
- render reference: mono S16 corresponding to the signal actually sent toward the DAC;
- output: mono S16;
- I/O rates: 8/16/24/32/48 kHz, limited by `AP_BUILD_MAX_IO_RATE_HZ`;
- internal rates: 8 or 16 kHz, limited by `AP_BUILD_MAX_INTERNAL_RATE_HZ`.

Standalone float DSP modules use normalized float samples and the same 10 ms cadence. Resampler APIs accept only supported 10 ms input/output geometries. Partial buffer overlap is unsupported unless explicitly documented.

## Build capability and identity

Compile-time composition:

```text
AP_BUILD_PIPELINE=ON|OFF
AP_MODULES=RESAMPLER,HPF,BF,SYNC,ACTIVITY,AEC,RES,NS,AGC,VAD
```

The generated installed `audio_pipeline_build.h` is the compile-time capability source of truth. The single `ap_build_info()` API returns one complete immutable `ap_build_info_t` containing semantic version, module mask, geometry, selected AEC/NS/SIMD/resampler backends, fast-math state, the effective BF direction-tracking capability, source revision, compiler/target/build identity and configuration SHA-256. `AP_BUILD_BF_DIRECTION_TRACKING` and `ap_build_info_t.bf_direction_tracking` report the effective compiled capability rather than requiring a product to infer it from CMake arguments.

When `AP_BUILD_BF_DIRECTION_TRACKING == 0`, the standalone beamformer rejects a nonzero `track_direction` with `AP_ESTATE` without changing module state or output. Calling it with `track_direction == 0` remains available. The high-level pipeline observes the same compiled capability when selecting its tracking policy.

Fixed-direction dual-microphone BF, including LITE, retains the existing narrow hard-contamination protection. Every four processed BF frames it observes the current fixed lag without updating steering, lag scores or the tracking counter. Two valid observations supporting the same trustworthy channel confirm the route; eight consecutive valid recovery observations release it. Both observed channels must exceed one normalized S16 LSB RMS. Invalid/quiet observations clear pending confirmation and recovery counts while preserving a confirmed hard route. Fixed/tracking mode transitions also invalidate unfinished evidence and retain a confirmed route. Entering or leaving SAFE clears unfinished BF confirmation/recovery and restarts the observation cadence; repeatedly setting the same quality does not restart evidence. A confirmed hard route survives the SAFE interval for BF resumption. This path does not enable the tracking soft fallback or classify arbitrary disconnection, clipping or polarity faults. SAFE bypasses BF and continues to use mic0.

Health routing produces a complete frame without an added buffer or look-ahead. Route changes have no crossfade, and upstream HPF tails can delay recovery eligibility; frame completeness is not a claim of click-free intercom audio. The measured boundaries and original failed observations are retained in the [dual-mic health result](research/frontend-evolution-v1/DUALMIC_FIXED_HEALTH_V1_RESULT.zh-CN.md).

A module omitted from the build has no standalone implementation TU or embedded pipeline state.

## Build-time SKU envelope

The following are physical binary limits, not tuning suggestions:

```text
AP_BUILD_MAX_IO_RATE_HZ
AP_BUILD_MAX_INTERNAL_RATE_HZ
AP_BUILD_MAX_MIC_CHANNELS
AP_BUILD_MAX_DELAY_MS
AP_BUILD_MAX_AEC_TAIL_MS
AP_RUNTIME_QUEUE_DEPTH
AP_ENABLE_BF_DIRECTION_TRACKING=ON|OFF
```

Configuration outside the compiled envelope returns `AP_EINVAL`. A smaller envelope can reduce AEC partitions, SYNC history, scratch geometry and runtime queue storage.

## Runtime pipeline composition

`ap_config_t.stages` selects a topology-safe subset of compiled DSP stages. Stage order is fixed; the mask does not define a DAG.

Validation rules include:

- unknown/uncompiled stage -> `AP_ESTATE`;
- BF requires two microphones;
- high-level AEC requires SYNC and Activity/DTD support;
- RES requires AEC;
- delay/drift policy requires SYNC;
- enabled floating configuration parameters must be finite and in range.

RESAMPLER and Activity are supporting modules rather than public `AP_STAGE_*` bits. RAW/resampler-only is valid with `stages == 0`.

## Caller-owned state

Synchronous DSP does not allocate persistent state.

```c
_Alignas(AP_PIPELINE_STATE_ALIGNMENT)
static unsigned char pipeline_mem[AP_PIPELINE_STATE_MAX_BYTES];
```

- pipeline alignment: 16 bytes;
- public pipeline hard ceiling: 80,000 bytes;
- `ap_pipeline_state_size()` returns the exact selected-graph requirement.

Standalone modules use `AP_MODULE_STATE_ALIGNMENT`, `AP_MODULE_STATE_MAX_BYTES` and exact module state-size functions.

Linux runtime uses `AP_RUNTIME_STATE_ALIGNMENT`, `AP_RUNTIME_STATE_MAX_BYTES` and exact runtime size APIs. Flight Recorder storage is separate caller-owned memory sized by `ap_flight_recorder_state_size()`.

Hosted state-size measurements live only in [`ci/resource-baseline.json`](../ci/resource-baseline.json) and its generated human view [`docs/generated/RESOURCE_BASELINE.md`](generated/RESOURCE_BASELINE.md). Those values are regression evidence, not target-board RAM claims.

## Standalone module lifecycle

Stateful standalone modules follow:

```text
state_size -> aligned caller storage -> init -> process/reset/status
```

Resampler, HPF, BF, SYNC, Activity, AEC, RES, NS, AGC and VAD expose deterministic reset semantics when stateful. Wrappers reuse the same private implementation as the high-level pipeline.

Activity/DTD is independently available for applications that compose SYNC + Activity + AEC themselves. Standalone AEC consumes aligned microphone/reference frames plus explicit far-end/double-talk decisions.

## Resampler contract

`AP_RESAMPLER_MODE=BANDLIMITED|FAST` is compile-time.

Standalone resampler calls use the same supported 10 ms geometry as the pipeline:

| API | Input frames | Output frames |
|---|---|---|
| `ap_module_resampler_input_s16()` | I/O: 80, 160, 240, 320 or 480 | Internal: 80 or 160 |
| `ap_module_resampler_output_s16()` | Internal: 80 or 160 | I/O: 80, 160, 240, 320 or 480 |

I/O and internal frame counts must also fit `AP_BUILD_MAX_IO_RATE_HZ` and `AP_BUILD_MAX_INTERNAL_RATE_HZ`, respectively. Input channel count must be in `1..AP_BUILD_MAX_MIC_CHANNELS`, and the selected channel must be in range. Unsupported geometry returns `AP_EINVAL` before changing resampler history or output. Arbitrary partial-frame conversion is not supported.

`ap_module_resampler_filter_delay_samples()` accepts exact supported rate pairs in either direction and reports delay in input-rate samples. It returns zero for unsupported pairs or paths with no FIR delay.

- `BANDLIMITED` is the default and applies fixed small FIR filters to supported downsampling ratios;
- `FAST` is the explicit lower-cost interpolation/decimation option;
- state preserves history across 10 ms frames;
- reset restores deterministic initial history;
- filter delay is exposed and included in high-level algorithmic latency.

Neither mode is a compatibility alias.

## Fixed-geometry reference policy

Reference alignment is orthogonal to CALL/ASSISTANT use case and resource class. The shipped default remains adaptive: `initial_delay_ms` supplies the startup delay while `enable_delay_tracking=1` and `enable_clock_drift_compensation=1` allow acoustic correlation to update the reference alignment when SYNC is present.

For products whose direct speaker/DAC-to-microphone/ADC geometry is stable, the current configuration surface supports an explicit fixed-geometry policy without adding a parallel API or changing ABI:

```c
ap_config_t cfg = ap_config_default(AP_PROFILE_CALL);
cfg.initial_delay_ms = calibrated_anchor_ms;
cfg.enable_delay_tracking = 0u;
cfg.enable_clock_drift_compensation = 0u;
```

Under this policy, the configured delay is a startup/fallback causal anchor, acoustic correlation delay chasing is disabled, and correlation-derived drift compensation is disabled. Trusted hardware timestamp observation remains authoritative and may update the active reference delay. A stream/timeline reset restores the configured `initial_delay_ms` anchor.

Fixed geometry is not a generic replacement for adaptive alignment and must not be inferred from robot/device motion alone. See [`docs/FIXED_GEOMETRY_REFERENCE.md`](FIXED_GEOMETRY_REFERENCE.md) for the evidence boundary and promotion gates.

## Timestamp, discontinuity and echo-path contract

`ap_pipeline_observe_io_timestamps()` is optional. Capture and render timestamps must describe corresponding hardware positions in the same monotonic clock domain. Invalid or out-of-envelope observations return `AP_EINVAL`.

Timestamp differences are rounded to the nearest sample and validated without integer wraparound. Rejected observations leave alignment, observation counters and the AEC convergence epoch unchanged. Large absolute timestamps remain valid when their difference is valid. The standalone SYNC timestamp API follows the same validation rule.

Correlation-based delay updates are ambiguity-gated. Small delay/drift corrections require the winning peak to be separated from non-local competitors; a large correlation route-change candidate must remain consistent for three search epochs before it is committed and stale AEC convergence is reset. Trusted hardware timestamps and explicit application path-change notifications remain authoritative and are not delayed by the correlation confirmation policy.

Correlation-derived drift uses the capture samples processed between successful acoustic lag observations, including frames whose correlations were rejected. Render enqueue counts do not provide this time base. Reference drift credit accumulates over that same elapsed capture interval when a previous acoustic basis is valid; rejected observations do not shorten this interval to 100 ms. The exact normal 100 ms rate and credit calculation order, 0.95/0.05 smoothing, ppm clamp, alignment-error feedback, per-observation slip limit and interpolation policy remain unchanged. An invalidated basis does not supply an elapsed interval; the first accepted observation retains the previous nominal credit update while anchoring the next interval.

Disabling delay tracking or drift compensation invalidates the previous acoustic rate basis. Re-enabling first establishes a new basis without differencing against the disabled interval. A valid hardware timestamp still updates alignment immediately and resets the reported drift; the next acoustic observation establishes its own rate basis. A confirmed correlation route jump anchors the new delay at its capture position when drift compensation is enabled. Stream reset clears the clock, and a capture-rate change or capture-counter rollover invalidates the old basis before proceeding. These basis rules do not qualify seamless sample-rate changes or replace explicit discontinuity/reset handling. Invalid public calls leave the time base unchanged.

This timestamp authority is unchanged when callers select fixed geometry through the existing configuration flags: a valid hardware timestamp observation may update the active reference delay even though acoustic tracking and correlation-derived drift compensation are disabled. Subsequent acoustic correlation cannot chase that timestamp-calibrated result while `enable_delay_tracking` remains zero.

`ap_pipeline_notify_echo_path_change()` represents product-known route/path replacement. `ap_pipeline_notify_stream_discontinuity()` represents capture/render gaps, clock reset, XRUN or codec reopen and clears time-dependent state deterministically.

With the Linux runtime, applications must not mutate the owned pipeline concurrently. Supply per-frame timestamps/discontinuities through `ap_frame_metadata_t` to `ap_runtime_submit_frame()`, or enqueue explicit controls through `ap_runtime_command()`.

Capture and render gap metadata update their respective counters independently. A flagged direction with a zero lost-frame count contributes one unknown-length gap frame; a direction without its discontinuity flag contributes none. One metadata boundary resets time-dependent state once, even when both directions have gaps. The discontinuity event's single `arg1` loss summary remains the maximum of the flagged counts. The explicit discontinuity command's shared `lost_frames` applies to each flagged direction.

The ALSA runtime example propagates capture/playback recovery that resets the PCM queue through `AP_FRAME_XRUN` and the affected directional discontinuity flag. Loss is unknown, so the affected count is zero; it does not invent a measured loss length. An XRUN recovery or a suspend recovery that falls back to `snd_pcm_prepare()` discards a partial capture frame or restarts the full playback frame, keeping the submitted 10 ms capture/reference frame within the new epoch. A successful `snd_pcm_resume()` preserves queued samples: the example retains the partial transfer and does not synthesize a gap. Recoverable interruption also preserves the partial transfer. The local XRUN diagnostic count includes suspend attempts, including successful lossless resumes. Failed recovery terminates the example.

## Linux runtime lifecycle

The runtime has one lifecycle and one metric surface:

```c
ap_runtime_config_t cfg = ap_runtime_config_default();
ap_runtime_options_t opts = ap_runtime_options_default();

ap_runtime_open(memory, memory_size, pipeline, &cfg, &opts, &runtime);
ap_runtime_start(runtime);
ap_runtime_submit_frame(runtime, mic, render_or_null, metadata_or_null);
ap_runtime_receive(runtime, output, metrics_or_null);
ap_runtime_read_metrics(runtime, &runtime_metrics);
ap_runtime_stop(runtime);
ap_runtime_deinit(runtime);
```

`ap_runtime_open()` validates caller-owned state, basic scheduling/overload policy and extensible runtime options. `ap_runtime_submit_frame()` is the only frame producer API and always accepts optional metadata. `ap_runtime_read_metrics()` returns the complete long-running runtime metric structure.

If pthread attribute initialization fails, `ap_runtime_start()` returns `AP_ESTATE` without creating a worker and leaves the runtime stopped for a later retry. It must not silently fall back to default thread attributes and discard a requested `dsp_stack_bytes`. An invalid stack size still returns `AP_EINVAL`.

After `ap_runtime_start()`, the worker is the sole owner of the supplied pipeline until `ap_runtime_stop()` has joined it and returned. A stop request alone does not release ownership. A concurrent single control producer may continue to queue commands while stop is in progress; tuning admission uses only its producer-side projection until the worker has joined. Commands not consumed before stop remain queued for a later start. Start and Flight Recorder attachment return `AP_ESTATE` while stop is in progress. Lifecycle calls must be serialized, and all API users must be quiescent before deinit destroys runtime resources.

If `ap_runtime_options_t.lock_memory` is enabled, the runtime performs best-effort bounded `mlock()` only on the caller-owned runtime and pipeline arenas and releases those locks on stop. The SDK never invokes process-global `mlockall()`; worker-stack prefaulting and process-wide realtime memory policy remain product responsibilities.

## Runtime control ownership

`ap_runtime_command()` is a bounded single-producer control queue. Commands are applied only at frame boundaries and support:

- echo-path change;
- stream discontinuity;
- pipeline reset;
- explicit overload quality;
- tuning updates.

`AP_EFULL` means the application must retry or coalesce according to product policy. The runtime never creates an unbounded control backlog.

At each worker boundary, the runtime applies only the commands present when that boundary begins, at most `AP_RUNTIME_COMMAND_QUEUE_DEPTH`. Commands accepted while it drains are deferred to a later boundary. Continuous control submission therefore cannot extend one drain indefinitely and prevent the worker from returning to audio work or its stop check.

Tuning admission is checked against the full AGC pair that will exist when the DSP worker applies the command, using a producer-side projection of the target/limiter pair advanced by accepted queued commands. Once stop has completed, the caller owns the supplied pipeline and may change tuning through `ap_pipeline_apply_tuning()`; before the next tuning admission and before start, the runtime rebuilds its projection from the pipeline's current tuning and replays still-pending tuning commands in FIFO order. If a caller-owned direct change makes an already accepted pending sequence pair-invalid, the next tuning command and `ap_runtime_start()` fail with `AP_ESTATE` until the live pipeline is repaired. While the worker runs or is stopping, the runtime never re-reads worker-owned pipeline state and continues from the producer projection only.

## Output backpressure contract

Accepted capture frames advance DSP state even when the output consumer is late. If the output queue is full, runtime still processes the frame into bounded scratch, increments `output_drop_events`, emits a best-effort event and discards only output publication. AEC/SYNC/NS/AGC/VAD state and timeline continue to advance.

Input queue overflow remains explicit `AP_EFULL`: a frame that was never accepted cannot be processed and should be represented by discontinuity/lost-frame metadata when appropriate.

An application must not wait indefinitely for one output per accepted frame: dropped publication has no later completion. The ALSA runtime example bounds final completion waiting to two seconds and exits with failure on output loss, a failed completion or timeout. This application cleanup deadline is not target-device DSP latency qualification. It stops/joins the worker before reading final direct pipeline metrics.

The example also treats uplink write or final buffered-close failure as a nonzero exit. Its far-end raw s16 input must contain complete two-byte samples; an incomplete sample is rejected. Repeating input must make sample progress after a rewind, so empty or truncated files cannot loop indefinitely. Valid short files still repeat to fill a frame; nonrepeating input keeps zero-padding its final partial frame and marks EOF. These file-I/O checks are application integration behavior, not acoustic or hardware qualification.

## Telemetry semantics

`ap_metrics_t.erle_valid` is true only for valid AEC far-end-only, non-double-talk observations. When SYNC reports a stale render stream, that capture does not advance `aec_convergence_frames` or update ERLE. This metric guard does not replace explicit gap notification. `aec_convergence_frames` and `aec_converged` describe the current convergence epoch. Route/path/discontinuity reset begins a new epoch.

AEC status exposes the active runtime adaptation stride. Stable far-end-only operation may increase stride; double talk/reference loss restores the configured fast cadence.

`ap_runtime_metrics_t` contains long-running 64-bit counters, failed-frame and pipeline-error state, queue high-water marks, discontinuity/gap/timestamp counters, RT setup failures, render/capture failures, sampled CPU migration, critical-event count, actual scheduler state and fixed-histogram DSP p50/p95/p99 estimates.

Each split 64-bit counter is read as a coherent value; different metric fields need not represent the same instant. `ap_runtime_get_critical_state()` retries while a critical-event snapshot is being written and returns fields from one completed event. Its `total_events` is a separately sampled, saturating event count.

## Diagnostics contract

`ap_runtime_receive_event()` returns fixed-size events from a small bounded ring. Delivery is best-effort; `event_drop_events` is authoritative for notification loss. Persistent state belongs in `ap_runtime_metrics_t`.

Flight Recorder triggering is independent of event-ring capacity. An eligible event can freeze the recorder even if event publication itself is dropped.

The realtime worker never opens/writes files, formats JSON/log lines or allocates heap storage for diagnostics. See `docs/DIAGNOSTICS.md`.

## Threading

Synchronous pipeline/module APIs are caller-serialized and create no threads. Runtime producer, consumer and control paths follow their documented SPSC ownership assumptions. Complete per-frame `ap_metrics_t` snapshots travel with output slots; control-plane runtime metrics use runtime-owned atomics and do not inspect worker-mutated pipeline memory.

ThreadSanitizer CI validates this ownership model.

## Status semantics

| Status | Meaning |
|---|---|
| `AP_OK` | operation completed |
| `AP_EINVAL` | NULL, bad alignment, bad version/size, non-finite/out-of-range value, unsupported geometry or dependency violation |
| `AP_ENOMEM` | caller state buffer is too small |
| `AP_ESTATE` | feature not compiled or invalid lifecycle/state |
| `AP_EFULL` | bounded producer/control queue full |
| `AP_EEMPTY` | bounded consumer/event queue empty |

`AP_ENOMEM` is never a generic invalid-argument status.

## Configuration dimensions

Independent dimensions are:

- use case: CALL / ASSISTANT;
- runtime resource class: TINY / LOW / STANDARD;
- reference alignment policy: adaptive or fixed geometry through existing SYNC config fields;
- compiled module set;
- compiled SKU envelope;
- runtime stage subset;
- runtime overload quality: FULL / LITE / SAFE;
- optional diagnostics policy.

CPU model does not imply any one resource class.

## Compile-time backend contract

```text
AP_AEC_BACKEND=MDF|NLMS
AP_NS_ESTIMATOR=EMA|MCRA
AP_SIMD_BACKEND=SCALAR|NEON
AP_RESAMPLER_MODE=BANDLIMITED|FAST
AP_ENABLE_LINUX_RUNTIME=ON|OFF
AP_ENABLE_FAST_MATH=ON|OFF
AP_ENABLE_BF_DIRECTION_TRACKING=ON|OFF
```

The current public surface has no parallel compatibility aliases for retired API generations or removed build/stage switches.
