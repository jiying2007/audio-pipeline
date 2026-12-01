/* Apache-2.0; research-only synthetic envelope-lease admission contract.
 * No audio, restoration, cryptographic or physical path authority.
 * State, request and output storage must be valid and non-overlapping.
 */
#include <stdint.h>
#include <stddef.h>

#define LT11_START 1u
#define LT11_FRAME 2u
#define LT11_HEALTHY 7u
#define LT11_SYNTHETIC 1u
#define LT11_MAX_LEASE_FRAMES 8u

enum lt11_status {
    LT11_INVALID = 0, LT11_LOCKED = 1, LT11_NEEDS_LEASE = 2,
    LT11_SYNTHETIC_LEASE_VALID = 3, LT11_EXPIRED = 4
};
struct lt11_grant {
    uint64_t authority, serial, epoch, path, scope;
    uint64_t issued, first, last, common, differential;
};
struct lt11_request {
    uint64_t kind, epoch, frame, path, scope, healthy, has_grant;
    struct lt11_grant grant;
};
struct lt11_state {
    uint64_t epoch, frame, path, scope, highest_serial;
    uint64_t locked, active, first, last, common, differential;
};
struct lt11_output { uint64_t status, common, differential; };

static void clear_lease(struct lt11_state *s)
{
    s->active = 0; s->first = 0; s->last = 0;
    s->common = 0; s->differential = 0;
}
static void lock_epoch(struct lt11_state *s)
{
    clear_lease(s); s->locked = 1;
}
static int report(struct lt11_output *o, enum lt11_status status)
{
    if (o != NULL) o->status = (uint64_t)status;
    return (int)status;
}
static int lock_and_report(struct lt11_state *s, struct lt11_output *o)
{
    lock_epoch(s);
    return report(o, LT11_LOCKED);
}
int lt11_step(struct lt11_state *s, const struct lt11_request *r,
              struct lt11_output *o)
{
    if (o != NULL) *o = (struct lt11_output){0};
    if (s == NULL) return report(o, LT11_INVALID);
    if (r == NULL || o == NULL) {
        lock_epoch(s);
        return report(o, LT11_INVALID);
    }
    if (r->kind == LT11_START) {
        if (r->epoch <= s->epoch || r->frame != 0 || r->path == 0 ||
            r->scope == 0 || r->healthy != LT11_HEALTHY || r->has_grant != 0)
            return lock_and_report(s, o);
        clear_lease(s);
        s->epoch = r->epoch; s->frame = 0; s->path = r->path;
        s->scope = r->scope; s->locked = 0;
        return report(o, LT11_NEEDS_LEASE);
    }
    if (r->kind != LT11_FRAME || s->locked || s->epoch == 0 ||
        r->epoch != s->epoch || r->path != s->path || r->scope != s->scope ||
        r->healthy != LT11_HEALTHY || s->frame == UINT64_MAX ||
        r->frame != s->frame + 1 || r->has_grant > 1)
        return lock_and_report(s, o);
    s->frame = r->frame;
    if (r->has_grant != 0) {
        const struct lt11_grant *g = &r->grant;
        if (g->authority != LT11_SYNTHETIC || g->serial <= s->highest_serial ||
            g->epoch != s->epoch || g->path != s->path || g->scope != s->scope ||
            g->issued >= g->first || g->issued >= s->frame ||
            g->first > s->frame || g->last < s->frame || g->last < g->first ||
            g->last - g->first >= LT11_MAX_LEASE_FRAMES ||
            g->common > UINT32_MAX || g->differential > UINT32_MAX)
            return lock_and_report(s, o);
        s->highest_serial = g->serial; s->active = 1;
        s->first = g->first; s->last = g->last;
        s->common = g->common; s->differential = g->differential;
    }
    if (!s->active) return report(o, LT11_NEEDS_LEASE);
    if (s->frame > s->last) {
        clear_lease(s);
        return report(o, LT11_EXPIRED);
    }
    o->common = s->common; o->differential = s->differential;
    return report(o, LT11_SYNTHETIC_LEASE_VALID);
}
