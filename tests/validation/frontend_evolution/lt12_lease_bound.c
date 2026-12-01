/* Apache-2.0; research-only synthetic composition of the frozen LT11 and LT7
 * contracts. No SDK linkage, physical authority, audio modification or grant
 * of restoration. Caller storage must be valid and non-overlapping.
 */
#include "lt11_lease.c"
#include "lt7_conditional_bound.c"

#define LT12_SOURCE_ID 73u

enum lt12_status {
    LT12_INVALID = 0, LT12_ABSTAIN = 1, LT12_INDETERMINATE = 2,
    LT12_SYNTHETIC_POSITIVE = 3
};
struct lt12_state {
    struct lt11_state lease;
    uint64_t accepted_serial, accepted_issued;
};
struct lt12_output {
    uint64_t status, lease_status, bound_evaluated, bound_status;
    uint64_t common_lower, differential_lower, physical_authority, restoration_allowed;
};
static void lt12_clear_provenance(struct lt12_state *s)
{
    s->accepted_serial = 0;
    s->accepted_issued = 0;
}
static int lt12_report(struct lt12_output *out, enum lt12_status status)
{
    if (out != NULL) out->status = (uint64_t)status;
    return (int)status;
}
static int lt12_invalidate(struct lt12_state *s, struct lt12_output *out)
{
    struct lt11_output ignored;
    (void)lt11_step(&s->lease, NULL, &ignored);
    lt12_clear_provenance(s);
    if (out != NULL) *out = (struct lt12_output){0};
    return lt12_report(out, LT12_INVALID);
}
int lt12_step(struct lt12_state *s, const struct lt11_request *r,
              const int16_t *common, const int16_t *differential,
              size_t samples, struct lt12_output *out)
{
    if (out != NULL) *out = (struct lt12_output){0};
    if (s == NULL) return lt12_report(out, LT12_INVALID);
    if (r == NULL || out == NULL) return lt12_invalidate(s, out);
    if (r->kind == LT11_START) {
        if (common != NULL || differential != NULL || samples != 0u)
            return lt12_invalidate(s, out);
    } else if (common == NULL || differential == NULL || samples != LT7_FRAME_SAMPLES) {
        return lt12_invalidate(s, out);
    }
    struct lt11_output lease;
    int status = lt11_step(&s->lease, r, &lease);
    out->lease_status = (uint64_t)status;
    if (status != LT11_SYNTHETIC_LEASE_VALID) {
        lt12_clear_provenance(s);
        return lt12_report(out, status == LT11_INVALID ? LT12_INVALID : LT12_ABSTAIN);
    }
    /* Never construct a zero-valued certificate from an abstaining lease. */
    if (r->has_grant == 1u) {
        s->accepted_serial = r->grant.serial;
        s->accepted_issued = r->grant.issued;
    }
    if (s->accepted_serial == 0u || s->accepted_serial != s->lease.highest_serial ||
        s->accepted_issued >= s->lease.first || lease.common > UINT32_MAX ||
        lease.differential > UINT32_MAX)
        return lt12_invalidate(s, out);
    const struct lt7_certificate certificate = {
        .authority = LT7_SYNTHETIC_FIXTURE_BOUND, .source_id = LT12_SOURCE_ID,
        .epoch = s->lease.epoch, .issued_frame = s->accepted_issued,
        .valid_from = s->lease.first, .valid_through = s->lease.last,
        .common_norm_upper = (uint32_t)lease.common,
        .differential_norm_upper = (uint32_t)lease.differential
    };
    struct lt7_result bound;
    int bstatus = lt7_synthetic_bound(common, differential, samples, r->epoch,
                                     r->frame, &certificate, &bound);
    if (bstatus != LT7_INDETERMINATE && bstatus != LT7_CONDITIONAL_NEAR_LOWER_BOUND)
        return lt12_invalidate(s, out);
    out->bound_evaluated = 1u;
    out->bound_status = (uint64_t)bstatus;
    out->common_lower = bound.common_lower_energy;
    out->differential_lower = bound.differential_lower_energy;
    return lt12_report(out, bstatus == LT7_CONDITIONAL_NEAR_LOWER_BOUND ?
                       LT12_SYNTHETIC_POSITIVE : LT12_INDETERMINATE);
}
