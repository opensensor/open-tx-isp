/* SPDX-License-Identifier: GPL-2.0 */
#include <assert.h>
#include <limits.h>
#include "../driver/t23/direct/fast_boot.h"

int main(void)
{
    unsigned int page[T23_HANDOFF_WORDS], i, n = 0;
    struct t23_handoff state = { .integration_time = 42 };
    struct t23_channels cfg = { 1, { 3, 640, 480, 0 }, { 2, 320, 240, 2 } };

    for (i = 0; i < T23_HANDOFF_WORDS; ++i)
        page[i] = i;
    page[0] = T23_HANDOFF_MAGIC + 1;
    assert(t23_read_handoff(page, 40, &state) == -1);
    page[0] = T23_HANDOFF_MAGIC;
    assert(t23_read_handoff(page, 39, &state) == -1);
    assert(t23_read_handoff(0, 40, &state) == -1);
    assert(t23_read_handoff(page, 40, 0) == -1);
    assert(state.integration_time == 42);
    assert(!t23_read_handoff(page, 40, &state));
    assert(state.integration_time == 6 && state.sensor_again == 7 && state.isp_gain == 8);
    assert(state.luma == 28 && state.ev == 29 && state.frame_count == 30);
    for (i = 0; i < 6; ++i)
        assert(state.awb_mf[i] == 31 + i);
    assert(state.ct == 37 && state.ct_last == 38 && state.night_mode == 39);

    assert(!t23_ignore_first_time(&cfg, 0, 0, &n, 1));
    assert(!t23_ignore_first_time(&cfg, 1, 1, &n, 1));
    assert(!t23_ignore_first_time(&cfg, 3, 0, &n, 1));
    assert(n == 0);
    assert(t23_ignore_first_time(&cfg, 1, 0, &n, 1));
    assert(!t23_ignore_first_time(&cfg, 1, 0, &n, 1));
    assert(n == 2);
    cfg.fs2.height = 0;
    assert(!t23_ignore_first_time(&cfg, 2, 0, &n, 3));
    assert(n == 2);
    cfg.direct_mode = 0;
    n = UINT_MAX;
    assert(t23_ignore_first_time(&cfg, 0, 0, &n, 0));
    assert(n == 0);
    return 0;
}
