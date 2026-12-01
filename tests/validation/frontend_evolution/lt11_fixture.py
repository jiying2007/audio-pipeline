"""Frozen deterministic synthetic input alphabet; contains no audio."""
from itertools import product

MAX = (1 << 64) - 1
ALPHABET = ('TICK','GRANT','BAD_SCOPE_GRANT','STALE_REPLAY','GAP',
            'PATH_CHANGE','CONTEXT_LOST','RESET','REVOKE')
STATE_FIELDS = ('epoch','frame','path','scope','highest_serial','locked','active',
                'first','last','common','differential')
GRANT_FIELDS = ('authority','serial','epoch','path','scope','issued','first','last','common','differential')
REQ_FIELDS = ('kind','epoch','frame','path','scope','healthy','has_grant')


def request(kind=2, epoch=1, frame=1, path=11, scope=73, healthy=7, grant=None, **overrides):
    r = dict(kind=kind, epoch=epoch, frame=frame, path=path, scope=scope, healthy=healthy,
             has_grant=int(grant is not None), grant=grant or dict.fromkeys(GRANT_FIELDS,0))
    r.update(overrides)
    return r


def grant(epoch=1, frame=1, path=11, scope=73, serial=1, **overrides):
    g = dict(authority=1, serial=serial, epoch=epoch, path=path, scope=scope,
             issued=frame-1, first=frame, last=frame+1, common=3, differential=5)
    g.update(overrides)
    return g


def start(epoch=1, path=11, scope=73, **overrides):
    return request(kind=1,epoch=epoch,frame=0,path=path,scope=scope,**overrides)


def cases():
    # Driver does not read the C or Python model state.
    for ordinal, actions in enumerate(product(ALPHABET, repeat=4)):
        epoch,frame,path = 1,0,11
        last_grant = None
        events = [start()]
        for step, action in enumerate(actions,1):
            if action == 'RESET':
                epoch += 1; frame = 0; path = 11
                events.append(start(epoch,path)); continue
            frame += 2 if action == 'GAP' else 1
            if action == 'PATH_CHANGE': path += 1
            g = None
            if action == 'GRANT':
                g = grant(epoch,frame,path,serial=step)
                last_grant = g.copy()
            elif action == 'BAD_SCOPE_GRANT':
                g = grant(epoch,frame,path,scope=74,serial=step)
            elif action == 'STALE_REPLAY':
                g = last_grant.copy() if last_grant else grant(epoch,frame,path,serial=0)
            events.append(request(kind=3 if action=='REVOKE' else 2,epoch=epoch,frame=frame,
                                  path=path,healthy=3 if action=='CONTEXT_LOST' else 7,grant=g))
        yield ordinal, actions, [(r,True,True) for r in events]


def boundaries():
    # Event tuple: request (None is null), output-present, state-present.
    def yes(*events): return [(r,True,True) for r in events]
    g = grant()
    valid = request(grant=g)
    S = start()
    return [
      ('before_start',yes(request(grant=g))),
      ('initial_and_inclusive_expiry',yes(S,valid,request(frame=2),request(frame=3),request(frame=4))),
      ('renewal_prior_to_expiry',yes(S,valid,request(frame=2,grant=grant(frame=2,serial=2,last=9)),request(frame=3))),
      ('lease_length_8',yes(S,request(grant=grant(last=8)),*[request(frame=i) for i in range(2,10)])),
      ('lease_length_9',yes(S,request(grant=grant(last=9)))),
      ('single_frame_lease',yes(S,request(grant=grant(last=1)),request(frame=2))),
      ('issued_current',yes(S,request(grant=grant(issued=1)))),
      ('issued_equals_first',yes(S,request(frame=1,grant=grant(issued=1,first=1)))),
      ('future_interval',yes(S,request(grant=grant(first=2,last=3)))),
      ('reversed_interval',yes(S,request(grant=grant(first=2,last=1)))),
      ('stale_interval',yes(S,request(frame=1,grant=grant(first=0,last=0,issued=0)))),
      ('serial_rollback',yes(S,valid,request(frame=2,grant=grant(frame=2,serial=1)))),
      ('zero_serial',yes(S,request(grant=grant(serial=0)))),
      ('wrong_grant_epoch',yes(S,request(grant=grant(epoch=2)))),
      ('wrong_grant_path',yes(S,request(grant=grant(path=12)))),
      ('wrong_grant_scope',yes(S,request(grant=grant(scope=74)))),
      ('unadmitted_authority',yes(S,request(grant=grant(authority=2)))),
      ('zero_grant_scope',yes(S,request(grant=grant(scope=0)))),
      ('max_uint32_bounds',yes(S,request(grant=grant(common=2**32-1,differential=2**32-1)))),
      ('bound_overflow',yes(S,request(grant=grant(common=2**32)))),
      ('zero_bounds_valid',yes(S,request(grant=grant(common=0,differential=0)))),
      ('render_loss_then_fresh_grant_rejected',yes(S,valid,request(frame=2,healthy=5),request(frame=3,grant=grant(frame=3,serial=2)))),
      ('explicit_revoke_and_new_epoch',yes(S,valid,request(kind=3,frame=2),start(2),request(epoch=2,grant=grant(epoch=2,serial=2)))),
      ('start_rollback_preserves_lock',yes(S,valid,start(1),request(frame=2,grant=grant(frame=2,serial=2)))),
      ('epoch_max_wrap',yes(start(MAX),request(epoch=MAX,grant=grant(epoch=MAX)),start(0))),
      ('frame_gap',yes(S,valid,request(frame=3))),
      ('frame_duplicate',yes(S,valid,request(frame=1))),
      ('frame_max_gap',yes(S,request(frame=MAX))),
      ('epoch_mismatch',yes(S,request(epoch=2))),
      ('path_change',yes(S,valid,request(frame=2,path=12))),
      ('lt10_challenge_scope_event',yes(S,valid,request(frame=2,scope=11111),request(frame=3,scope=11111,grant=grant(frame=3,scope=11111,serial=2)))),
      ('invalid_start_grant',yes(request(kind=1,frame=0,grant=g))),
      ('invalid_start_scope',yes(start(scope=0))),
      ('invalid_start_path',yes(start(path=0))),
      ('invalid_start_health',yes(start(healthy=0))),
      ('malformed_grant_presence',yes(S,request(has_grant=2))),
      ('unknown_event',yes(S,request(kind=99))),
      ('null_request',yes(S,valid)+[(None,True,True)]+yes(request(frame=2,grant=grant(frame=2,serial=2)))),
      ('null_output',yes(S,valid)+[(request(frame=2),False,True)]+yes(request(frame=2))),
      ('null_state',yes(S,valid)+[(request(frame=2),True,False)]+yes(request(frame=2))),
      ('global_serial_after_reset',yes(S,request(grant=grant(serial=9)),start(2),request(epoch=2,grant=grant(epoch=2,serial=8)))),
      ('new_epoch_new_serial',yes(S,request(grant=grant(serial=9)),start(2),request(epoch=2,grant=grant(epoch=2,serial=10)))),
      ('healthy_but_no_grant',yes(S,request(),request(frame=2))),
    ]
