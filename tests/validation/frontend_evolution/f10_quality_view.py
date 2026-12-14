"""Check the six exact R12 insertions before replaying historical CI contracts."""
import hashlib


R12_SHA256 = "af0c3cb6276e993bd2665ee5a7a98f61064fca0ad1052ba4cb03ac2ebdd9e308"
R11_SHA256 = "468cedcc6341d00053fb3b416fe708cf72ae729533a18c74d73a7eef99fb6ec7"
INSERTIONS = (
    "          # R12_SELECTION_B3_BEGIN\n          if [ \"$version\" = 2.3.67 ]; then\n            script=tests/validation/frontend_evolution/fe09_b3_f0_deadline_r12_qualification.py\n            source_kind=forward-r12-f10-v1\n          else\n",
    "          fi\n          # R12_SELECTION_B3_END\n",
    "      - name: Preserve distinct FE09 B3-F0 R12 F10 source evidence and failures\n        if: always() && (steps.fe09_b3_f0.outcome == 'success' || steps.fe09_b3_f0.outcome == 'failure') && steps.fe09_b3_f0.outputs.source_kind == 'forward-r12-f10-v1'\n        uses: actions/upload-artifact@043fb46d1a93c77aae656e7c1c64a875d1fc6a0a # v7.0.1\n        with:\n          name: frontend-fe09-b3-f0-forward-r12-f10-v1-${{ github.run_id }}-attempt-${{ github.run_attempt }}\n          path: fe09-b3-f0/\n          if-no-files-found: error\n          retention-days: 30\n",
    "          # R12_SELECTION_F0_BEGIN\n          if [ \"$version\" = 2.3.67 ]; then\n            script=tests/validation/frontend_evolution/fe09_t3s3_f0_call_resource_r12_qualification.py\n            source_kind=forward-r12-f10-v1\n          else\n",
    "          fi\n          # R12_SELECTION_F0_END\n",
    "      - name: Preserve distinct FE09 F0 R12 F10 source resource evidence and failures\n        if: always() && (steps.fe09_t3s3_f0.outcome == 'success' || steps.fe09_t3s3_f0.outcome == 'failure') && steps.fe09_t3s3_f0.outputs.source_kind == 'forward-r12-f10-v1'\n        uses: actions/upload-artifact@043fb46d1a93c77aae656e7c1c64a875d1fc6a0a # v7.0.1\n        with:\n          name: frontend-fe09-t3s3-f0-forward-r12-f10-v1-${{ github.run_id }}-attempt-${{ github.run_attempt }}\n          path: fe09-t3s3-f0/\n          if-no-files-found: error\n          retention-days: 30\n",
)


def prior_quality(data):
    if hashlib.sha256(data).hexdigest() != R12_SHA256:
        raise AssertionError("unexpected F10 quality workflow bytes")
    for block in INSERTIONS:
        raw = block.encode()
        if data.count(raw) != 1:
            raise AssertionError("ambiguous R12 dispatcher or upload block")
        data = data.replace(raw, b"", 1)
    if hashlib.sha256(data).hexdigest() != R11_SHA256:
        raise AssertionError("R11 quality workflow not restored")
    return data
