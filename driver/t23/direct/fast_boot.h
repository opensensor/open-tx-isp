/* SPDX-License-Identifier: GPL-2.0 */
#ifndef TX_ISP_T23_DIRECT_FAST_BOOT_H
#define TX_ISP_T23_DIRECT_FAST_BOOT_H

/* Native 32-bit words from a stable, little-endian copy of g_ae_para. */
#define T23_HANDOFF_MAGIC 0x55aaaa55u
#define T23_HANDOFF_WORDS 40u

struct t23_handoff {
    unsigned int integration_time, sensor_again, isp_gain;
    unsigned int luma, ev, frame_count;
    unsigned int awb_mf[6];
    unsigned int ct, ct_last, night_mode;
};

/* Validate before publishing any AE or AWB state. */
int t23_read_handoff(const unsigned int *page, unsigned int words,
                     struct t23_handoff *out);

struct t23_frame_config {
    unsigned int buffers, width, height, zbuffer_type;
};

struct t23_channels {
    unsigned int direct_mode;
    struct t23_frame_config fs1, fs2;
};

int t23_zbuffer_user_mask(const struct t23_channels *cfg, unsigned int channel);
int t23_ignore_first_time(const struct t23_channels *cfg, unsigned int channel,
                          unsigned int inhibit, unsigned int *count, int limit);

#endif
