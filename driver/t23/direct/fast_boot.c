/* SPDX-License-Identifier: GPL-2.0 */
#include "fast_boot.h"

int t23_read_handoff(const unsigned int *page, unsigned int words,
                     struct t23_handoff *out)
{
    unsigned int i;

    if (!out || !page || words < T23_HANDOFF_WORDS || page[0] != T23_HANDOFF_MAGIC)
        return -1;

    /* tx_isp_cp_riscv_ae_reslut and the individual start getters. */
    out->integration_time = page[0x18 / 4];
    out->sensor_again = page[0x1c / 4];
    out->isp_gain = page[0x20 / 4];
    out->luma = page[0x70 / 4];
    out->ev = page[0x74 / 4];
    out->frame_count = page[0x78 / 4];

    /* tx_isp_get_awb_start returns awb_mf[2] and awb_mf[3]. */
    for (i = 0; i < 6; ++i)
        out->awb_mf[i] = page[0x7c / 4 + i];
    out->ct = page[0x94 / 4];
    out->ct_last = page[0x98 / 4];
    out->night_mode = page[0x9c / 4];
    return 0;
}

int t23_zbuffer_user_mask(const struct t23_channels *cfg, unsigned int channel)
{
    switch (channel) {
    case 0:
        return !cfg->direct_mode;
    case 1:
        if (cfg->fs1.zbuffer_type == 2)
            return 1;
        /* The branch at .text+0x11360 falls through to the FS2 check. */
        /* fall through */
    case 2:
        return cfg->fs2.zbuffer_type == 2;
    default:
        return 0;
    }
}

int t23_ignore_first_time(const struct t23_channels *cfg, unsigned int channel,
                          unsigned int inhibit, unsigned int *count, int limit)
{
    const struct t23_frame_config *fs;
    unsigned int old;

    if (inhibit || !t23_zbuffer_user_mask(cfg, channel))
        return 0;
    if (channel) {
        fs = channel == 1 ? &cfg->fs1 : &cfg->fs2;
        if (!fs->buffers || !fs->width || !fs->height)
            return 0;
    }

    /* MIPS addiu wraps even after the signed slt test stops succeeding. */
    old = (*count)++;
    return (int)old < limit;
}
