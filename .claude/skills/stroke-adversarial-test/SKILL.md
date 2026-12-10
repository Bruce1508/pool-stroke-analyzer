---
name: stroke-adversarial-test
description: "Test invalid uploads, corrupt files, missing keypoints, short clips, extreme settings, security boundaries, and unusual user interactions."
---
# stroke-adversarial-test

Read requirements and failure modes independently of implementer tests. Choose plausible counterexamples: no stroke/person, occlusion, wrong arm, low fps, invalid file, resource exhaustion within safe bounds, stale state, persistence mismatch. Use approved local fixtures, temporary DB and isolated localhost. Verify controlled error/uncertainty and no fake success. Never use production or personal data without consent. Reproduce findings, add regression tests through implementation agent and rerun changed paths. Distinguish unsupported input from defects; blocked if tool/data missing.
