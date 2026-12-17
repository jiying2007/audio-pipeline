cmake_minimum_required(VERSION 3.16)
file(SHA256 "${BASE}" sha)
if(NOT sha STREQUAL "d833adf82c2d1734e6c874506a933c909df4ddb8ea2c5549463787b0f833096d" OR EXISTS "${OUT}")
    message(FATAL_ERROR "Expected 366 and unused destination")
endif()
file(READ "${BASE}" code)
string(REPLACE "FE-F10-366." "FE-F10-367. Onset diagnostics." code "${code}")
string(REPLACE "    setup = setups([])" [=[    setup = setups([])
    prior = evidence("366.results", "c446f4b48dd6de908c9a5eaabf8124358d2d0b7e1ffc7c100706f625463eb1a8")["development"]["rows"]
    indexed = {(r["index"], r["offset"]): r for r in prior}
    controls = {}
    for (k, lead), (_, _, bg, *_) in setup.items():
        controls[k, lead] = np.column_stack([m.features(bg)@w-cut for m, w, cut in models[k]])]=] code "${code}")
string(REPLACE "        requests = []" "        requests, margins = [], []" code "${code}")
string(REPLACE "            requests.append(x@weights > cutoff)" [=[            margins.append(x@weights-cutoff)
            requests.append(margins[-1] > 0)]=] code "${code}")
string(REPLACE "        return row" [=[        if row != indexed[i, offset]:
            raise ValueError("366 drift")
        values = np.column_stack(margins)
        background = controls[k, lead]
        ends = (np.arange(330)+2)*160
        if not np.array_equal(values[ends <= start], background[ends <= start]):
            raise ValueError("noncausal")
        errors = np.flatnonzero(speech & (old | new | extended))
        if bool(len(errors)) != row["new"]["false"]:
            raise ValueError("event drift")
        trace = []
        near = {int(e)+d for e in errors for d in (-1, 0, 1)}
        for j in sorted(set(range(147, 151)) | {t for t in near if 0 <= t < 330}):
            a, b = j*160, (j+2)*160
            overlap = max(0, min(b, start+16000)-max(a, start))
            if (bool(overlap) or bool(lead and a < 16000)) != speech[j]:
                raise ValueError("overlap")
            delta = pair[a:b].astype("=f4")-bg[a:b].astype("=f4")
            trace.append(dict(hop=j, overlap=overlap, different=np.count_nonzero(delta, axis=0).tolist(),
                              margins=values[j].tolist(), control=background[j].tolist(),
                              mask=int(mask[j]), active=bool(extended[j])))
        row.update(trace=trace, errors=errors.tolist())
        return row]=] code "${code}")
if(NOT code MATCHES "event drift")
    message(FATAL_ERROR "Instrumentation")
endif()
file(WRITE "${OUT}" "${code}")
