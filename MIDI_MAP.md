# Default MIDI CC map

Every parameter has a CC. Your own mappings (MAP button or Enter on the control screen)
override any entry. They are saved in ~/.local/share/catacomb/midi_map.json and stay the
same when you load a scene. Shift+M on the control screen goes back to this chart.

## Channel 1: osc A, osc B

| CC | Parameter | Range |
| --- | --- | --- |
| 1 | osca_freq | 0.250 to 120.0 |
| 2 | osca_vfreq | 0.000 to 4.000 |
| 3 | osca_speed | -4.000 to 4.000 |
| 4 | osca_phase | 0.000 to 1.000 |
| 5 | osca_rot | 0.000 to 1.000 |
| 7 | osca_shape | lines / rings / spiral / grid / noise |
| 8 | osca_pw | 0.050 to 0.950 |
| 9 | osca_sharp | 0.000 to 1.000 |
| 10 | osca_fold | 0.000 to 1.000 |
| 11 | osca_lpf | 0.000 to 1.000 |
| 12 | osca_hpf | 0.000 to 1.000 |
| 13 | osca_quant | 0 to 16 |
| 14 | osca_fm | 0.000 to 4.000 |
| 15 | osca_level | 0.000 to 1.000 |
| 16 | oscb_freq | 0.250 to 120.0 |
| 17 | oscb_vfreq | 0.000 to 4.000 |
| 18 | oscb_speed | -4.000 to 4.000 |
| 19 | oscb_phase | 0.000 to 1.000 |
| 20 | oscb_rot | 0.000 to 1.000 |
| 21 | oscb_shape | lines / rings / spiral / grid / noise |
| 22 | oscb_pw | 0.050 to 0.950 |
| 23 | oscb_sharp | 0.000 to 1.000 |
| 24 | oscb_fold | 0.000 to 1.000 |
| 25 | oscb_lpf | 0.000 to 1.000 |
| 26 | oscb_hpf | 0.000 to 1.000 |
| 27 | oscb_quant | 0 to 16 |
| 28 | oscb_fm | 0.000 to 4.000 |
| 29 | oscb_level | 0.000 to 1.000 |

## Channel 2: osc mix + color, mixer

| CC | Parameter | Range |
| --- | --- | --- |
| 1 | oscb_sync | off / on |
| 2 | osc_combine | mix / ring / diff / max / wrap |
| 3 | osc_balance | 0.000 to 1.000 |
| 4 | color_hue | 0.000 to 1.000 |
| 5 | color_spread | 0.000 to 2.000 |
| 7 | color_sat | 0.000 to 1.000 |
| 8 | color_steps | 0 to 16 |
| 9 | mix_a_src | cam A / cam B / osc / feedback / black |
| 10 | mix_b_src | cam A / cam B / osc / feedback / black |
| 11 | mix_under | cam A / cam B / osc / feedback / black |
| 12 | mix_mode | crossfade to darkest |
| 13 | mix_xfade | 0.000 to 1.000 |
| 14 | key_thresh | 0.000 to 1.000 |
| 15 | key_soft | 0.001 to 0.500 |
| 16 | key_invert | off / on |
| 17 | key_hue | 0.000 to 1.000 |
| 18 | key_tol | 0.000 to 1.000 |
| 19 | xkey_metric | hue / chroma / rgb |
| 20 | color_b_offset | 0.000 to 1.000 |

## Channel 3: strip cam A

| CC | Parameter | Range |
| --- | --- | --- |
| 1 | sa_detail | -1.000 to 1.000 |
| 2 | sa_edge | 0.000 to 1.000 |
| 3 | sa_bright | -0.500 to 0.500 |
| 4 | sa_contrast | 0.250 to 3.000 |
| 5 | sa_gamma | 0.300 to 3.000 |
| 7 | sa_sat | 0.000 to 2.000 |
| 8 | sa_hue | -0.500 to 0.500 |
| 9 | sa_red | 0.000 to 2.000 |
| 10 | sa_green | 0.000 to 2.000 |
| 11 | sa_blue | 0.000 to 2.000 |
| 12 | sa_swap | rgb / rbg / grb / gbr / brg / bgr |
| 13 | sa_solar | 0.000 to 1.000 |
| 14 | sa_invert | 0.000 to 1.000 |
| 15 | sa_quant | 0 to 16 |
| 16 | sa_tear | 0.000 to 1.000 |
| 17 | sa_block | 0.000 to 1.000 |
| 18 | sa_rgbshift | 0.000 to 1.000 |
| 19 | sa_drop | 0.000 to 1.000 |
| 20 | sa_crush | 0.000 to 1.000 |
| 21 | sa_disp | 0.000 to 1.000 |
| 22 | sa_freeze | off / on |
| 23 | sa_x | -1.000 to 1.000 |
| 24 | sa_y | -1.000 to 1.000 |
| 25 | sa_zoom | 0.250 to 4.000 |
| 26 | sa_mirror | off / left-right / top-bottom / both |
| 27 | sa_mirstyle | reflect / copy |

## Channel 4: strip cam B

| CC | Parameter | Range |
| --- | --- | --- |
| 1 | sb_detail | -1.000 to 1.000 |
| 2 | sb_edge | 0.000 to 1.000 |
| 3 | sb_bright | -0.500 to 0.500 |
| 4 | sb_contrast | 0.250 to 3.000 |
| 5 | sb_gamma | 0.300 to 3.000 |
| 7 | sb_sat | 0.000 to 2.000 |
| 8 | sb_hue | -0.500 to 0.500 |
| 9 | sb_red | 0.000 to 2.000 |
| 10 | sb_green | 0.000 to 2.000 |
| 11 | sb_blue | 0.000 to 2.000 |
| 12 | sb_swap | rgb / rbg / grb / gbr / brg / bgr |
| 13 | sb_solar | 0.000 to 1.000 |
| 14 | sb_invert | 0.000 to 1.000 |
| 15 | sb_quant | 0 to 16 |
| 16 | sb_tear | 0.000 to 1.000 |
| 17 | sb_block | 0.000 to 1.000 |
| 18 | sb_rgbshift | 0.000 to 1.000 |
| 19 | sb_drop | 0.000 to 1.000 |
| 20 | sb_crush | 0.000 to 1.000 |
| 21 | sb_disp | 0.000 to 1.000 |
| 22 | sb_freeze | off / on |
| 23 | sb_x | -1.000 to 1.000 |
| 24 | sb_y | -1.000 to 1.000 |
| 25 | sb_zoom | 0.250 to 4.000 |
| 26 | sb_mirror | off / left-right / top-bottom / both |
| 27 | sb_mirstyle | reflect / copy |

## Channel 5: strip feedback

| CC | Parameter | Range |
| --- | --- | --- |
| 1 | sf_detail | -1.000 to 1.000 |
| 2 | sf_edge | 0.000 to 1.000 |
| 3 | sf_bright | -0.500 to 0.500 |
| 4 | sf_contrast | 0.250 to 3.000 |
| 5 | sf_gamma | 0.300 to 3.000 |
| 7 | sf_sat | 0.000 to 2.000 |
| 8 | sf_hue | -0.500 to 0.500 |
| 9 | sf_red | 0.000 to 2.000 |
| 10 | sf_green | 0.000 to 2.000 |
| 11 | sf_blue | 0.000 to 2.000 |
| 12 | sf_swap | rgb / rbg / grb / gbr / brg / bgr |
| 13 | sf_solar | 0.000 to 1.000 |
| 14 | sf_invert | 0.000 to 1.000 |
| 15 | sf_quant | 0 to 16 |
| 16 | sf_tear | 0.000 to 1.000 |
| 17 | sf_block | 0.000 to 1.000 |
| 18 | sf_rgbshift | 0.000 to 1.000 |
| 19 | sf_drop | 0.000 to 1.000 |
| 20 | sf_crush | 0.000 to 1.000 |
| 21 | sf_disp | 0.000 to 1.000 |

## Channel 6: feedback, output

| CC | Parameter | Range |
| --- | --- | --- |
| 1 | fb_amount | 0.000 to 1.000 |
| 2 | fb_mode | mix / add / lighten / difference |
| 3 | fb_key | 0.000 to 1.000 |
| 4 | fb_zoom | 0.900 to 1.100 |
| 5 | fb_rot | -0.100 to 0.100 |
| 7 | fb_x | -0.020 to 0.020 |
| 8 | fb_y | -0.020 to 0.020 |
| 9 | fb_hue | -0.100 to 0.100 |
| 10 | fb_decay | 0.800 to 1.020 |
| 11 | fb_displace | 0.000 to 0.050 |
| 12 | fb_wrap | black / mirror |
| 13 | out_mirror | off / horiz / vert / quad |
| 14 | out_kaleido | 0 to 16 |
| 15 | out_bright | -0.500 to 0.500 |
| 16 | out_contrast | 0.250 to 3.000 |
| 17 | out_sat | 0.000 to 2.000 |
| 18 | out_invert | 0.000 to 1.000 |
| 19 | out_posterize | 0 to 16 |
| 20 | out_fade | 0.000 to 1.000 |
| 21 | out_black | off / on |
| 22 | out_black_time | 0.000 to 10.0 |

## Channel 7: lfo 1, lfo 2, lfo 3, lfo 4, env + clock + seq, macros

| CC | Parameter | Range |
| --- | --- | --- |
| 1 | lfo1_rate | 0.010 to 20.0 |
| 2 | lfo1_shape | sine / tri / saw / ramp / square / s&h / smooth |
| 3 | lfo1_sync | free / clock |
| 4 | lfo1_div | 1/16 / 1/8 / 1/4 / 1/2 / 1 / 2 / 4 / 8 |
| 5 | lfo1_phase | 0.000 to 1.000 |
| 7 | lfo2_rate | 0.010 to 20.0 |
| 8 | lfo2_shape | sine / tri / saw / ramp / square / s&h / smooth |
| 9 | lfo2_sync | free / clock |
| 10 | lfo2_div | 1/16 / 1/8 / 1/4 / 1/2 / 1 / 2 / 4 / 8 |
| 11 | lfo2_phase | 0.000 to 1.000 |
| 12 | lfo3_rate | 0.010 to 20.0 |
| 13 | lfo3_shape | sine / tri / saw / ramp / square / s&h / smooth |
| 14 | lfo3_sync | free / clock |
| 15 | lfo3_div | 1/16 / 1/8 / 1/4 / 1/2 / 1 / 2 / 4 / 8 |
| 16 | lfo3_phase | 0.000 to 1.000 |
| 17 | lfo4_rate | 0.010 to 20.0 |
| 18 | lfo4_shape | sine / tri / saw / ramp / square / s&h / smooth |
| 19 | lfo4_sync | free / clock |
| 20 | lfo4_div | 1/16 / 1/8 / 1/4 / 1/2 / 1 / 2 / 4 / 8 |
| 21 | lfo4_phase | 0.000 to 1.000 |
| 22 | env_attack | 0.001 to 4.000 |
| 23 | env_decay | 0.010 to 8.000 |
| 24 | bpm | 30.0 to 240.0 |
| 25 | seq_on | off / on |
| 26 | seq_len | 1 to 16 |
| 27 | seq_div | 1/16 / 1/8 / 1/4 / 1/2 / 1 / 2 / 4 / 8 |
| 28 | macro1 | 0.000 to 1.000 |
| 29 | macro2 | 0.000 to 1.000 |
| 30 | macro3 | 0.000 to 1.000 |
| 31 | macro4 | 0.000 to 1.000 |

## Channel 8: mod matrix

| CC | Parameter | Range |
| --- | --- | --- |
| 1 | mod1_src | off to camB hue |
| 2 | mod1_dst | (none) to sb_mirstyle |
| 3 | mod1_depth | -1.000 to 1.000 |
| 4 | mod2_src | off to camB hue |
| 5 | mod2_dst | (none) to sb_mirstyle |
| 7 | mod2_depth | -1.000 to 1.000 |
| 8 | mod3_src | off to camB hue |
| 9 | mod3_dst | (none) to sb_mirstyle |
| 10 | mod3_depth | -1.000 to 1.000 |
| 11 | mod4_src | off to camB hue |
| 12 | mod4_dst | (none) to sb_mirstyle |
| 13 | mod4_depth | -1.000 to 1.000 |
| 14 | mod5_src | off to camB hue |
| 15 | mod5_dst | (none) to sb_mirstyle |
| 16 | mod5_depth | -1.000 to 1.000 |
| 17 | mod6_src | off to camB hue |
| 18 | mod6_dst | (none) to sb_mirstyle |
| 19 | mod6_depth | -1.000 to 1.000 |
| 20 | mod7_src | off to camB hue |
| 21 | mod7_dst | (none) to sb_mirstyle |
| 22 | mod7_depth | -1.000 to 1.000 |
| 23 | mod8_src | off to camB hue |
| 24 | mod8_dst | (none) to sb_mirstyle |
| 25 | mod8_depth | -1.000 to 1.000 |

## Channel 9: web sources, web patch

| CC | Parameter | Range |
| --- | --- | --- |
| 1 | web_oscA_sig | luma / red / green / blue / hue / sat |
| 2 | web_oscB_sig | luma / red / green / blue / hue / sat |
| 3 | web_camA_sig | luma / red / green / blue / hue / sat |
| 4 | web_camB_sig | luma / red / green / blue / hue / sat |
| 5 | web_fb_sig | luma / red / green / blue / hue / sat |
| 7 | web_oscA_to_oscA_freq | -1.000 to 1.000 |
| 8 | web_oscB_to_oscA_freq | -1.000 to 1.000 |
| 9 | web_camA_to_oscA_freq | -1.000 to 1.000 |
| 10 | web_camB_to_oscA_freq | -1.000 to 1.000 |
| 11 | web_fb_to_oscA_freq | -1.000 to 1.000 |
| 12 | web_oscA_to_oscA_phase | -1.000 to 1.000 |
| 13 | web_oscB_to_oscA_phase | -1.000 to 1.000 |
| 14 | web_camA_to_oscA_phase | -1.000 to 1.000 |
| 15 | web_camB_to_oscA_phase | -1.000 to 1.000 |
| 16 | web_fb_to_oscA_phase | -1.000 to 1.000 |
| 17 | web_oscA_to_oscB_freq | -1.000 to 1.000 |
| 18 | web_oscB_to_oscB_freq | -1.000 to 1.000 |
| 19 | web_camA_to_oscB_freq | -1.000 to 1.000 |
| 20 | web_camB_to_oscB_freq | -1.000 to 1.000 |
| 21 | web_fb_to_oscB_freq | -1.000 to 1.000 |
| 22 | web_oscA_to_oscB_phase | -1.000 to 1.000 |
| 23 | web_oscB_to_oscB_phase | -1.000 to 1.000 |
| 24 | web_camA_to_oscB_phase | -1.000 to 1.000 |
| 25 | web_camB_to_oscB_phase | -1.000 to 1.000 |
| 26 | web_fb_to_oscB_phase | -1.000 to 1.000 |
| 27 | web_oscA_to_camA_disp | -1.000 to 1.000 |
| 28 | web_oscB_to_camA_disp | -1.000 to 1.000 |
| 29 | web_camA_to_camA_disp | -1.000 to 1.000 |
| 30 | web_camB_to_camA_disp | -1.000 to 1.000 |
| 31 | web_fb_to_camA_disp | -1.000 to 1.000 |
| 64 | web_oscA_to_camA_hue | -1.000 to 1.000 |
| 65 | web_oscB_to_camA_hue | -1.000 to 1.000 |
| 66 | web_camA_to_camA_hue | -1.000 to 1.000 |
| 67 | web_camB_to_camA_hue | -1.000 to 1.000 |
| 68 | web_fb_to_camA_hue | -1.000 to 1.000 |
| 69 | web_oscA_to_camB_disp | -1.000 to 1.000 |
| 70 | web_oscB_to_camB_disp | -1.000 to 1.000 |
| 71 | web_camA_to_camB_disp | -1.000 to 1.000 |
| 72 | web_camB_to_camB_disp | -1.000 to 1.000 |
| 73 | web_fb_to_camB_disp | -1.000 to 1.000 |
| 74 | web_oscA_to_camB_hue | -1.000 to 1.000 |
| 75 | web_oscB_to_camB_hue | -1.000 to 1.000 |
| 76 | web_camA_to_camB_hue | -1.000 to 1.000 |
| 77 | web_camB_to_camB_hue | -1.000 to 1.000 |
| 78 | web_fb_to_camB_hue | -1.000 to 1.000 |
| 79 | web_oscA_to_key_tol | -1.000 to 1.000 |
| 80 | web_oscB_to_key_tol | -1.000 to 1.000 |
| 81 | web_camA_to_key_tol | -1.000 to 1.000 |
| 82 | web_camB_to_key_tol | -1.000 to 1.000 |
| 83 | web_fb_to_key_tol | -1.000 to 1.000 |
| 84 | web_oscA_to_fb_zoom | -1.000 to 1.000 |
| 85 | web_oscB_to_fb_zoom | -1.000 to 1.000 |
| 86 | web_camA_to_fb_zoom | -1.000 to 1.000 |
| 87 | web_camB_to_fb_zoom | -1.000 to 1.000 |
| 88 | web_fb_to_fb_zoom | -1.000 to 1.000 |
| 89 | web_oscA_to_fb_rot | -1.000 to 1.000 |
| 90 | web_oscB_to_fb_rot | -1.000 to 1.000 |
| 91 | web_camA_to_fb_rot | -1.000 to 1.000 |
| 92 | web_camB_to_fb_rot | -1.000 to 1.000 |
| 93 | web_fb_to_fb_rot | -1.000 to 1.000 |

## MASTER knob: CC 102 (any channel)

CC 102 always edits the selected (highlighted) parameter, on every page. Set one knob on your
controller to send CC 102. Change the number with `master_cc` in config.toml, or press K /
note 28 (E1) and turn a knob to pick it.

## Button notes (any channel)

Change these numbers in config.toml. Names use C-1 for note 0 (most controllers). If yours calls note 0 "C-2", subtract 1 from each octave number.

| Note | Name | Action |
| --- | --- | --- |
| 0 | C-1 | MAP: hold it and turn a knob to put that knob on the selected parameter. Hold it and hit a pad to make that pad open the page on screen |
| 1 | C#-1 | Open page 1: osc A |
| 2 | D-1 | Open page 2: osc B |
| 3 | D#-1 | Open page 3: osc mix + color |
| 4 | E-1 | Open page 4: mixer |
| 5 | F-1 | Open page 5: strip cam A |
| 6 | F#-1 | Open page 6: strip cam B |
| 7 | G-1 | Open page 7: strip feedback |
| 8 | G#-1 | Open page 8: feedback |
| 9 | A-1 | Open page 9: output |
| 10 | A#-1 | Open page 10: lfo 1 |
| 11 | B-1 | Open page 11: lfo 2 |
| 12 | C0 | Open page 12: lfo 3 |
| 13 | C#0 | Open page 13: lfo 4 |
| 14 | D0 | Open page 14: env + clock + seq |
| 15 | D#0 | Open page 15: macros |
| 16 | E0 | Open page 16: mod matrix |
| 17 | F0 | Open page 17: web sources |
| 18 | F#0 | Open page 18: web patch |
| 19 | G0 | Previous parameter on the page |
| 20 | G#0 | Next parameter on the page |
| 21 | A0 | Selected parameter to zero (gains like contrast go to 1.0, "no change") |
| 22 | A#0 | Selected parameter back to its default |
| 23 | B0 | Fade to black on / off (time: out_black_time on the output page) |
| 24 | C1 | Zero the whole page on screen |
| 25 | C#1 | INIT: the whole synth to a clean start (camera A unprocessed on the output, cameras normal, no feedback, no modulation, everything neutral). Same as Shift+Backspace |
| 26 | D1 | Previous page |
| 27 | D#1 | Next page |
| 28 | E1 | Pick a different MASTER knob: press it, then turn a knob (K on the keyboard does the same, Shift+K turns it off) |

## Other MIDI messages

| Message | Action |
| --- | --- |
| Note on 29 (F1) and up (any channel) | Fires the envelope, velocity sets its level |
| Program change 0 to 7 | Loads scene 1 to 8 |
| Clock | Sets tempo for synced LFOs and the sequencer |
| Start / Stop | Resets / pauses the sequencer |

