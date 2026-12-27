# MAATRAM frontend redesign

## What changed
- Added an Apple-inspired gold / amber / orange visual layer using the supplied 15-color palette.
- Added pointer-responsive 3D card tilt, hover elevation, moving glass reflections, animated section accents, and page/modal entrance transitions.
- Added progressive in-view reveals for dashboard cards and other key surfaces.
- Enhanced login hero lighting and ambient floating elements.
- Added reduced-motion and touch-device fallbacks.

## Compatibility
- Existing React pages, API client, routes, authentication/session logic, and backend integration were not intentionally changed.
- New motion behaviour is additive and isolated in `src/components/MaatramExperience.jsx` and `src/styles/maatram-immersive.css`.
- Existing `three`, `framer-motion`, and UI dependencies are retained. No new dependency was added.

## Build
Run `npm install`, then `npm run build` from the `frontend` directory.
