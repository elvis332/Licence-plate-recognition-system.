# Release workflow — v0.9
1. Review the feature branch in GitHub/Gitea. Run Python tests and React build. Commit tracked source changes.
2. On a clean reviewed checkout, run python -m scripts.build_release --output release/. Review ZIP includes Git source, docs, scripts and built UI only; no actual operational data. CI creates a review ZIP after backend and frontend checks. Company logo is present only when separately imported and approved.
3. For Windows offline candidate, first run scripts/prepare_offline.ps1 on connected Windows x64/Python 3.13. Then run python -m scripts.build_release --offline --output release/. The package includes the built logo, wheel files and resolved dependency list. Offline OCR model/cache readiness must still be tested under the intended Windows service identity.
4. Verify ZIP checksum from trusted delivery channel, then python -m scripts.verify_release <zip>. Manifest consistency is not a digital signature; validate source commit with Valen. Copy to approved internal storage only.
5. Follow VALEN_HANDOVER.md. Never deploy or overwrite live data automatically. No gate actuation exists.
