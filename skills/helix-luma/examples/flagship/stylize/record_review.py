#!/usr/bin/env python3
"""Record an implementation-worker visual SelfQA after actually opening evidence.

This script deliberately cannot mark independent acceptance. It updates only
review metadata; fixture pixels and expected hashes are not regenerated here.
"""
from __future__ import annotations

import datetime
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTES = {
    'STY-01': (
        'SelfQA, not acceptance: inspected original, immediate previous, primary/edited results, '
        'delivery previews, critical leaf/vein and radial-flower crops, plus affected-region overlay. '
        'Leaf and flower identity and one-pixel veins remain readable; broad planes simplify without '
        'obvious stair bands in the primary. No neural/new-detail or universal structure-identity claim.'
    ),
    'STY-02': (
        'SelfQA, not acceptance: inspected original, immediate previous, primary/edited results, '
        'delivery previews, native product and protected-letter crops, mask overlay, and wide-edge control. '
        'The selected 10-level/0.25 mix avoids the earlier coarse product split; both painted marks remain '
        'coherent, fabric simplifies, lettering is exact, and no oversized false texture contours were seen. '
        'The separate control metric remains fixture-local, not a universality guarantee.'
    ),
    'STY-03': (
        'SelfQA, not acceptance: inspected original, immediate previous, primary/edited results, '
        'delivery previews, native face/body and transparent-contour crops, mask overlay, and light/dark backings. '
        'Body curves are smooth; eyes and protected muzzle remain unchanged; no facial bands or magenta/dark '
        'transparent fringes were observed. Hidden RGB and alpha assertions remain separate machine evidence.'
    ),
}


def main():
    today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    for fixture_id, notes in NOTES.items():
        path = HERE / fixture_id / 'manifest.json'
        manifest = json.loads(path.read_text(encoding='utf-8'))
        evidence = manifest['evidence']
        seen = [manifest['previous'], manifest['output'], evidence['edited_output'],
                evidence['contact_sheet'], evidence['delivery_contact_sheet'],
                evidence['mask_overlay'], *evidence['native_crops']]
        if 'original' in evidence:
            seen.append(evidence['original'])
        if fixture_id == 'STY-03':
            seen.extend((evidence['light_dark_backings'], evidence['transparent_previous'],
                         evidence['transparent_output']))
        missing = [name for name in seen if not (HERE / fixture_id / name).is_file()]
        if missing:
            raise SystemExit(f'{fixture_id}: missing review evidence: {missing}')
        output_hash = manifest['expected']['sha256']
        import hashlib
        actual_hash = hashlib.sha256((HERE / fixture_id / manifest['output']).read_bytes()).hexdigest()
        if output_hash != actual_hash:
            raise SystemExit(f'{fixture_id}: expected hash does not match reviewed output')
        manifest['review'].update({
            'status': 'reviewed-local',
            'reviewer': 'River Pilot T406 implementation-worker self-review',
            'date': today,
            'notes': notes,
            'evidence_opened': seen,
            'record_command': 'python -B record_review.py',
            'acceptance': 'independent evaluator still required; this SelfQA is not acceptance',
        })
        path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        print(json.dumps({'fixture': fixture_id, 'review': 'reviewed-local',
                          'output_sha256': actual_hash, 'date': today}))


if __name__ == '__main__':
    main()
