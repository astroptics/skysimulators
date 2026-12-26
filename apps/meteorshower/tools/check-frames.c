// SPDX-License-Identifier: AGPL-3.0-only
// Development-only reference. See docs/frames.md for units and provenance.
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include "erfa_wrap.h"
#include "algos/utctt.h"

// No viewer logging runtime in this standalone check.
void dolog(int level, const char *msg, const char *func, const char *file, int line, ...)
{
    assert(0 && "Unexpected time conversion warning");
}

int main(void)
{
    const double utc = 52231 + (20 * 3600 + 24 * 60 + 46.506) / 86400;
    const double tt = utc2tt(utc);
    double dut1;
    assert(fabs(tt2utc(tt, &dut1) - utc) < 1e-10);
    assert(fabs((tt - utc) * 86400 - 64.184) < 1e-5);
    // Isolate the time argument to eraEra00, leaving the engine intact.
    const double full = eraEra00(2400000.5, utc);
    const double fast = eraEra00(2400000.5, utc + dut1 / 86400);
    const double arcsec = (fast - full) * 180 / M_PI * 3600;
    assert(fabs(arcsec - dut1 * 15.041067) < 0.0001);
    assert(fabs(arcsec + 1.009313) < 0.0001);
    printf("Observer rotation input, model DUT1 %+.6f s, fast minus full %+.6f arcsec\n",
           dut1, arcsec);

    // A synthetic nadir pick from 400 km along the geodetic normal.
    const double lon = 128 * M_PI / 180, lat = 26.5 * M_PI / 180;
    double ground[3], orbit[3], point[3], axis[3], flattening;
    assert(!eraGd2gc(1, lon, lat, 0, ground));
    assert(!eraGd2gc(1, lon, lat, 400000, orbit));
    assert(!eraEform(1, axis, &flattening));
    axis[1] = axis[0];
    axis[2] = axis[0] * (1 - flattening);
    const double up[] = {cos(lat)*cos(lon), cos(lat)*sin(lon), sin(lat)};
    double a = 0, b = 0, c = -1;
    for (int i = 0; i < 3; i++) {
        double p = orbit[i] / axis[i], d = -up[i] / axis[i];
        a += d*d;
        b += d*p;
        c += p*p;
    }
    const double range = (-b - sqrt(b*b - a*c)) / a;
    assert(fabs(range - 400000) < 1e-5);
    for (int i = 0; i < 3; i++) {
        point[i] = orbit[i] - range * up[i];
        assert(fabs(point[i] - ground[i]) < 1e-5);
    }
    double x, y, height;
    assert(!eraGc2gd(1, point, &x, &y, &height));
    assert(fabs(x - lon) < 1e-11 && fabs(y - lat) < 1e-11 && fabs(height) < 1e-5);
    // Failing control. A geocentric ray through the same satellite misses
    // the selected site even if it intersects the correct reference ellipsoid.
    double miss[3];
    for (int i = 0; i < 3; i++) miss[i] = orbit[i] / sqrt(1+c) - ground[i];
    assert(eraPm(miss) > 900);
    printf("Ground round trip passed, radial control misses by %.1f m\n", eraPm(miss));
}
