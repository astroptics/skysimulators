# Meteor reference scene

The event fixes the instant and phenomenon. An observer supplies a site.
Moving the camera changes framing and occlusion. Preserve these inputs
separately when comparing a local sky with a future map or orbital view.

| Quantity | Current Meteor convention | When exchanging results |
|---|---|---|
| Clock | JavaScript milliseconds, UTC MJD in the engine, TT for ephemerides. [Conversions](../engine/src/algos/utctt.c) can approximate UT1 by UTC outside covered dates. | Record scale, epoch, leap-second and Earth rotation inputs, model and precision. Distinguish observed UT1 from estimates. |
| Position | Latitude and east longitude in degrees in links, radians internally. The [observer](../engine/src/observer.h) takes metres above the ellipsoid. Unsurveyed elevations can default to zero. [Flight](../site/meteor/meteor-environment.js) uses a 6371 km sphere. | Specify frame, datum, units and uncertainty. Use double precision for Earth-fixed positions. A scenic panorama cannot establish a surveyed horizon. |
| Direction | [Engine frames](../engine/src/frames.h) use north, east, up locally. Geometric and refracted rays differ. Yaw increases eastward from north. FOV spans the short side. | Name origin, axes, handedness and corrections. Swap the first two components for east, north, up. Check winding and reverse picks. |
| Light | [Source and transport, observer and display](observer-pipeline.md) have distinct units and responsibilities. | Define path endpoints and occluders before integrating light. Preserve physical radiance independently of exposure. Do not change event geometry for weather or camera motion. |

## Reproduce

Run `python3 -B tools/check.py --browser release`. The [native test](../tools/check-frames.c)
also runs without a browser. It uses the bundled [ERFA implementation](../engine/ext_src/erfa/erfa.c)
and a synthetic camera 400 km along the WGS84 normal at 26.5° N, 128° E,
zero ellipsoidal height. Intersect the inward ray with the ellipsoid, recover
the point and invert to geodetic coordinates. Tolerances are 10 micrometres
and 1e-11 radians. The radial control misses by about 1008 m.

At MJD 52231 plus 20:24:46.506 UTC on 18 November 2001, TT minus UTC is
64.184 s. Check the round trip within 1e-10 day. The [observer code](../engine/src/observer.c)
passes UTC to Earth rotation on full update and UT1 on the fast path.
With the [current model](../engine/src/algos/deltat.c) DUT1 is −0.067104 s.
Changing just that argument shifts rotation by −1.009313 arcsec, within
0.0001 arcsec of the recorded difference. This discrepancy remains open
for separate scientific review. These are internal repeatability bounds.

The [packaged scene check](../tools/browser/reference.mjs) uses the same
instant and site, 2001 Leonids, High Tatras, ZHR zero, azimuth 161.543346°,
altitude 63.646964°, FOV 120°. Check restored settings within 1e-6 degree
or metre. The baseline geometric topocentric Sun in north, east, up is
(−0.2086525029, 0.9222331592, −0.3254998205), measured on the pre-migration
viewer. Compare normalized vectors within 1e-7 Euclidean distance. This
guards against release drift. It does not estimate ephemeris accuracy.
