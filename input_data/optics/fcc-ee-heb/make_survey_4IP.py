# -*- coding: utf-8 -*-
"""
Created on Mon Jun 28 14:24:28 2021

@author: Achance
"""

import numpy as np

dtype_svy = [('name', '<U50'), ('s', '<f8'), ('l', '<f8'), ('x', '<f8'), 
             ('y', '<f8'), ('z', '<f8'), ('angle', '<f8'), ('theta', '<f8')]

curv_dip = 13058.
len_sar = 10256.
len_lar = 10256.
len_lss = 1450.
len_ess = 2000.
len_dis = 553.

curv_dip = 9616.586*4/np.pi
len_sar = 9616.586
len_lar = 9616.586
len_lss = 1400.
len_ess = 2160.
lfodo = len_sar/176
len_dis = 10*lfodo
len_dis = 553.

ang_lar = 2*np.pi/8
ang_sar = 2*np.pi/8

step_ang = 1.e-3
list_len_sec = 4*[len_lss, len_ess]
list_ang_sec = 4*[ang_sar, ang_lar]
list_name_sec = [chr(ord("A")+x) for x in np.arange(8)]

ang_dis = len_dis/curv_dip

arr_svy = np.zeros(0, dtype=dtype_svy)
ang_loc = 0
dx_loc = -curv_dip
dz_loc = 0
s_loc = 0
n_ele = 0

for len_sec, ang_sec, name_sec in zip(
        list_len_sec, list_ang_sec, list_name_sec):
    arr_dis_left = ang_loc + np.arange(0, ang_dis, step_ang)[1:]
    arr_dis_right = ang_loc + ang_dis + np.arange(0, ang_dis, step_ang)[1:]
    arr_arc = ang_loc + 2*ang_dis + np.append(
            np.arange(0, ang_sec/2-ang_dis, step_ang)[1:],
            np.arange(ang_sec/2-ang_dis, ang_sec-2*ang_dis, step_ang),
        )
    
    n_ang = len(arr_dis_left)+len(arr_arc)+len(arr_dis_right)+5
    arr_loc = np.zeros(n_ang, dtype=dtype_svy)
    
    i_loc = 0
    th_loc = ang_loc
    arr_loc[i_loc]["name"] = '"S.DIS.L{}.H1"'.format(name_sec) 
    arr_loc[i_loc]["s"] = s_loc 
    arr_loc[i_loc]["l"] = 0 
    arr_loc[i_loc]["x"] = dx_loc + curv_dip*np.cos(ang_loc) 
    arr_loc[i_loc]["z"] = dz_loc + curv_dip*np.sin(ang_loc) 
    arr_loc[i_loc]["angle"] = 0 
    arr_loc[i_loc]["theta"] = th_loc     
    i_loc += 1
    
    for ii, ang in enumerate(arr_dis_left):
        n_ele += 1
        arr_loc[i_loc+ii]["name"] = '"ele_{:04d}"'.format(n_ele)
        arr_loc[i_loc+ii]["s"] = s_loc + (ii+1)*curv_dip*step_ang 
        arr_loc[i_loc+ii]["l"] = curv_dip*step_ang 
        arr_loc[i_loc+ii]["x"] = dx_loc + curv_dip*np.cos(ang) 
        arr_loc[i_loc+ii]["z"] = dz_loc + curv_dip*np.sin(ang) 
        arr_loc[i_loc+ii]["angle"] = step_ang 
        arr_loc[i_loc+ii]["theta"] = th_loc  + (ii+1)*step_ang
    i_loc += len(arr_dis_left)
    
    s_loc += curv_dip*ang_dis
    th_loc = ang_loc + ang_dis
    x_loc = dx_loc + curv_dip*np.cos(th_loc)
    z_loc = dz_loc + curv_dip*np.sin(th_loc)
    arr_loc[i_loc]["name"] = '"E.DIS.L{}.H1"'.format(name_sec) 
    arr_loc[i_loc]["s"] = s_loc 
    arr_loc[i_loc]["l"] = 0 
    arr_loc[i_loc]["x"] = x_loc
    arr_loc[i_loc]["z"] = z_loc
    arr_loc[i_loc]["angle"] = 0 
    arr_loc[i_loc]["theta"] = th_loc
    i_loc += 1

    x_loc -= len_sec/2*np.sin(th_loc)
    z_loc += len_sec/2*np.cos(th_loc)
    s_loc += len_sec/2
    arr_loc[i_loc]["name"] = '"IP{}"'.format(name_sec) 
    arr_loc[i_loc]["s"] = s_loc 
    arr_loc[i_loc]["l"] = 0 
    arr_loc[i_loc]["x"] = x_loc 
    arr_loc[i_loc]["z"] = z_loc 
    arr_loc[i_loc]["angle"] = 0 
    arr_loc[i_loc]["theta"] = th_loc
    i_loc += 1

    dx_loc -= len_sec*np.sin(th_loc)
    dz_loc += len_sec*np.cos(th_loc)
    x_loc -= len_sec/2*np.sin(th_loc)
    z_loc += len_sec/2*np.cos(th_loc)
    s_loc += len_sec/2
    arr_loc[i_loc]["name"] = '"S.DIS.R{}.H1"'.format(name_sec) 
    arr_loc[i_loc]["s"] = s_loc 
    arr_loc[i_loc]["l"] = 0 
    arr_loc[i_loc]["x"] = x_loc 
    arr_loc[i_loc]["z"] = z_loc 
    arr_loc[i_loc]["angle"] = 0 
    arr_loc[i_loc]["theta"] = th_loc 
    i_loc += 1
    
    for ii, ang in enumerate(arr_dis_right):
        n_ele += 1
        arr_loc[i_loc+ii]["name"] = '"ele_{:04d}"'.format(n_ele)
        arr_loc[i_loc+ii]["s"] = s_loc + (ii+1)*curv_dip*step_ang 
        arr_loc[i_loc+ii]["l"] = curv_dip*step_ang 
        arr_loc[i_loc+ii]["x"] = dx_loc + curv_dip*np.cos(ang) 
        arr_loc[i_loc+ii]["z"] = dz_loc + curv_dip*np.sin(ang) 
        arr_loc[i_loc+ii]["angle"] = step_ang 
        arr_loc[i_loc+ii]["theta"] = th_loc + (ii+1)*step_ang
    i_loc += len(arr_dis_right)
    
    s_loc += curv_dip*ang_dis
    th_loc = ang_loc + 2*ang_dis
    x_loc = dx_loc + curv_dip*np.cos(th_loc)
    z_loc = dz_loc + curv_dip*np.sin(th_loc)
    arr_loc[i_loc]["name"] = '"E.DIS.R{}.H1"'.format(name_sec) 
    arr_loc[i_loc]["s"] = s_loc 
    arr_loc[i_loc]["l"] = 0 
    arr_loc[i_loc]["x"] = x_loc
    arr_loc[i_loc]["z"] = z_loc
    arr_loc[i_loc]["angle"] = 0 
    arr_loc[i_loc]["theta"] = th_loc
    i_loc += 1
    
    for ii, ang in enumerate(arr_arc):
        n_ele += 1
        arr_loc[i_loc+ii]["name"] = '"ele_{:04d}"'.format(n_ele)
        arr_loc[i_loc+ii]["s"] = s_loc + (ii+1)*curv_dip*step_ang 
        arr_loc[i_loc+ii]["l"] = curv_dip*step_ang 
        arr_loc[i_loc+ii]["x"] = dx_loc + curv_dip*np.cos(ang) 
        arr_loc[i_loc+ii]["z"] = dz_loc + curv_dip*np.sin(ang) 
        arr_loc[i_loc+ii]["angle"] = step_ang 
        arr_loc[i_loc+ii]["theta"] = th_loc + (ii+1)*step_ang 
    i_loc += len(arr_arc)
    ang_loc += ang_sec
    s_loc += curv_dip*(ang_sec-2*ang_dis)
    
    arr_svy = np.append(arr_svy, arr_loc)

arr_loc = np.zeros(1, dtype=dtype_svy)

i_loc = 0
arr_loc[i_loc]["name"] = '"END_FCC"' 
arr_loc[i_loc]["s"] = s_loc 
arr_loc[i_loc]["l"] = 0 
arr_loc[i_loc]["x"] = dx_loc + curv_dip*np.cos(ang_loc) 
arr_loc[i_loc]["z"] = dz_loc + curv_dip*np.sin(ang_loc) 
arr_loc[i_loc]["angle"] = 0 
arr_loc[i_loc]["theta"] = ang_loc     
arr_svy = np.append(arr_svy, arr_loc)
arr_svy["theta"] *= -1

print(arr_svy)
header = """* NAME  S    L  X Y Z ANGLE  THETA
    $ %s %le %le %le %le %le %le %le"""
np.savetxt("FCCee_4IPs_PA31-1.0.svy", arr_svy, header=header, fmt=
           "%s %.18e %.18e %.18e %.18e %.18e %.18e %.18e",
           comments="")