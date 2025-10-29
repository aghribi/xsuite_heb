# -*- coding: utf-8 -*-
"""
Created on Tue Feb  2 11:17:40 2021

@author: Antoine Chance
@email: antoine.chance@cea.fr
"""

import numpy as np

from tools import myprint, print_sep

list_param = ["alfx", "betx", "alfy", "bety", "dx", "dpx", "dy", "dpy"]

def macro_save_ip(**kw):
    myprint(print_sep(), **kw)
    twiss = ",".join(["tw_ip{}->{}".format("num", x) for x in list_param])
    tw = "\n".join(["{0}_tw_ip{1} = tw_ip{1}->{0};".format(
        x, "num") for x in list_param])
    myprint("""SAVE_IP(num): MACRO = {{
        use, sequence = insertion_{num}, range=s.cell_snum/e.cell_snum;
        SAVEBETA, LABEL=TW_IP{num}, PLACE=IP{num};
        PRINT,TEXT="SAVES TWISS FUNCTIONS AT IP{num}";
        TWISS;
        value, {twiss};
        {tw}
        }};""".format(num="num", twiss=twiss, tw=tw), **kw)
    
def macro_match_cell_ip(**kw):
    myprint(print_sep(), **kw)
    myprint("""MATCH_CELL_s({num}, QX_TAR, QY_TAR): MACRO = {{
        use, sequence = insertion_{num}, range=s.cell_snum/e.cell_snum;
        match, sequence = insertion_{num};
        VARY, NAME=K1F.S{num}, lower=0;
        VARY, NAME=K1D.S{num}, upper=0;
        GLOBAL,SEQUENCE=insertion_{num},Q1=QX_TAR,Q2=QY_TAR;
        JACOBIAN,CALLS=10,TOLERANCE=TOL_TAR;
        ENDMATCH;
        EXEC, SAVE_IP({num});            
            }};""".format(
        num="num"), **kw)

def macro_match_chrom(**kw):
    myprint(print_sep(), **kw)
    myprint(r"""MATCH_CHROM(DQX_TAR, DQY_TAR): MACRO = {
        use, sequence = fcc_heb;
        match, sequence = fcc_heb;
        VARY, NAME=K2SF;
        VARY, NAME=K2SD;
        GLOBAL, SEQUENCE=fcc_heb, DQ1=DQX_TAR, DQ2=DQY_TAR;
        JACOBIAN, CALLS=10, TOLERANCE=TOL_TAR;
        ENDMATCH;
            };""", **kw)

def macro_save_ips(list_ip=np.arange(8)+1, **kw):        
    myprint(print_sep(), **kw)
    list_match = "\n".join(["exec, save_ip({});".format(x) for x in list_ip])
    myprint("""SAVE_IPS(): MACRO = {{
        {content}
            }};""".format(content = list_match), **kw)

def macro_match_cell_ips(list_ip=np.arange(8)+1, **kw):        
    myprint(print_sep(), **kw)
    list_match = "\n".join(
        ["exec, match_cell_s({}, QX_TAR, QY_TAR);".format(x) for x in list_ip])
    myprint("""MATCH_CELL_IPS(QX_TAR, QY_TAR): MACRO = {{
        {content}
            }};""".format(content = list_match), **kw)

def macro_save_cell_arc(nsec=8, **kw):
    myprint(print_sep(), **kw)
    twiss = ",".join([f"tw_cell_num->{x}" for x in list_param])
    tw = "\n".join([f"{x}_tw_cell_num = tw_cell_num->{x};" for x in list_param])
    myprint("""SAVE_CELL_ARC(num): MACRO = {{
        use, sequence = arc_num, range=s.cell_arc_num/e.cell_arc_num;
        SAVEBETA, LABEL=TW_CELL_num, PLACE=e.cell_arc_num;
        SAVEBETA, LABEL=TW_CELL_sss_num, PLACE=m.cell_arc_num;
        PRINT,TEXT="SAVES TWISS FUNCTIONS IN CELL OF ARC num";
        TWISS;
        value, {twiss};
        {tw}
        }};""".format(twiss=twiss, tw=tw), **kw)

    myprint(print_sep(), **kw)
    myprint("SAVE_CELL_ARCS(): MACRO={", **kw)
    for i in np.arange(nsec)+1:
        myprint(f"exec, SAVE_CELL_ARC({i});", **kw)
    myprint("};", **kw)

def macro_match_cell_arc(nsec=8, **kw):
    myprint(print_sep(), **kw)
    myprint("""MATCH_CELL_ARC(NUM, QX_TAR, QY_TAR): MACRO = {
        use, sequence = arc_num, range=s.cell_arc_num/e.cell_arc_num;
        match, sequence = arc_num;
        VARY, NAME=K1F.aNUM, lower=0;
        VARY, NAME=K1D.aNUM, upper=0;
        GLOBAL,SEQUENCE=arc_num,Q1=QX_TAR,Q2=QY_TAR;
        JACOBIAN,CALLS=10,TOLERANCE=TOL_TAR;
        ENDMATCH;
        EXEC, SAVE_CELL_ARC(num);            
            };""", **kw)

    myprint(print_sep(), **kw)
    myprint("MATCH_CELL_ARCS(): MACRO={", **kw)
    for i in np.arange(nsec)+1:
        myprint(f"exec, MATCH_CELL_ARC({i}, mux_a{i}, muy_a{i});", **kw)
    myprint("};", **kw)

def macro_save_cell_dis(nsec=8, **kw):
    for sec in ["left", "right"]:
        myprint(print_sep(), **kw)
        twiss = ",".join([f"tw_cell_dis_num_{sec}->{x}" for x in list_param])
        tw = "\n".join([f"{x}_tw_cell_dis_num_{sec} = tw_cell_dis_num_{sec}->{x};" for x in list_param])
        myprint("""SAVE_CELL_DIS_{sec}(num): MACRO = {{
            use, sequence = dis_{sec}.anum, range=s.cell_dis_num_{sec}/e.cell_dis_num_{sec};
            SAVEBETA, LABEL=TW_CELL_dis_num_{sec}, PLACE=e.cell_dis_num_{sec};
            SAVEBETA, LABEL=TW_CELL_dis_num_sss{sec[0]}, PLACE=m.cell_dis_num_{sec};
            PRINT,TEXT="SAVES TWISS FUNCTIONS IN {sec} DIS CELL num";
            TWISS;
            value, {twiss};
            {tw}
            }};""".format(twiss=twiss, tw=tw, sec=sec), **kw)
                        
    myprint(print_sep(), **kw)
    myprint("SAVE_CELL_DIS(): MACRO={", **kw)
    for i in np.arange(nsec)+1:
        myprint(f"exec, SAVE_CELL_DIS_LEFT({i});", **kw)
        myprint(f"exec, SAVE_CELL_DIS_RIGHT({i});", **kw)
    myprint("};", **kw)

def macro_match_cell_dis(nsec=8, **kw):
    for sec in ["LEFT", "RIGHT"]:
        myprint(print_sep(), **kw)
        myprint("""MATCH_CELL_DIS_{sec}(NUM, QX_TAR, QY_TAR): MACRO = {{
            use, sequence = dis_{sec}.anum, range=s.cell_dis_num_{sec}/e.cell_dis_num_{sec};
            match, sequence = dis_{sec}.anum;
            VARY, NAME=K1FDS{sec[0]}.aNUM, lower=0;
            VARY, NAME=K1DDS{sec[0]}.aNUM, upper=0;
            GLOBAL,SEQUENCE=dis_{sec}.anum,Q1=QX_TAR,Q2=QY_TAR;
            JACOBIAN,CALLS=10,TOLERANCE=TOL_TAR;
            ENDMATCH;
            EXEC, SAVE_CELL_DIS_{sec}(num);            
                }};""".format(sec=sec), **kw)

    myprint(print_sep(), **kw)
    myprint("MATCH_CELL_DIS(): MACRO={", **kw)
    for i in np.arange(nsec)+1:
        myprint(f"exec, MATCH_CELL_DIS_LEFT({i}, mux_dsl_a{i}, muy_dsl_a{i});", **kw)
        myprint(f"exec, MATCH_CELL_DIS_RIGHT({i}, mux_dsr_a{i}, muy_dsr_a{i});", **kw)
    myprint("};", **kw)

def macro_match_arc_dis(nsec=8, i0=7, nknobs=6, **kw):
    for sec in ["LEFT", "RIGHT"]:
        myprint(print_sep(), **kw)
        if sec[0] == "R":
            start, end = "s.dis_right.anum", "e1.dis_right.anum"
            tw1, tw2 = "tw_cell_sss_num", "tw_cell_dis_num_sssr"
        else:
            start, end = "s1.dis_left.anum", "e.dis_left.anum"
            tw1, tw2 = "tw_cell_dis_num_left", "tw_cell_num"           
        constraint = "\n".join(
            [f"constraint, range={end}, {x} = {tw2}->{x};" for x in list_param[:6]])
        vary = "\n".join([
            "vary, name=k1ds{0}.anum.{1}, {2}=0;".format(
            sec[0], x, "lower" if x%2==0 else "upper") \
                          for x in np.arange(nknobs)+i0])
        myprint("""MATCH_ARC_DIS_{sec}(num): MACRO = {{
            use, sequence = dis_{sec}.anum, range={start}/{end};
            match, sequence = dis_{sec}.anum, beta0={tw1};
            {vary}
            constraint, range={start}/{end}, betx<betxmax_disnum, bety<betymax_disnum;
            {constraint}
            SIMPLEX,CALLS=1000,TOLERANCE=TOL_TAR;
            LMDIF,CALLS=2000,TOLERANCE=TOL_TAR;
            JACOBIAN,CALLS=100,TOLERANCE=TOL_TAR,STRATEGY=3, BISEC=3;
            SIMPLEX,CALLS=1000,TOLERANCE=TOL_TAR;
            LMDIF,CALLS=2000,TOLERANCE=TOL_TAR;
            ENDMATCH;
                }};""".format(start=start,end=end,
            sec=sec, vary=vary, constraint=constraint, tw1=tw1), **kw)

    myprint(print_sep(), **kw)
    myprint("MATCH_ARC_DIS_ALL(): MACRO={", **kw)
    for i in np.arange(nsec)+1:
        myprint(f"exec, MATCH_ARC_DIS_LEFT({i});", **kw)
        myprint(f"exec, MATCH_ARC_DIS_RIGHT({i});", **kw)
    myprint("};", **kw)
            
            
def macro_match_arc_ip(nknobs_ds=6, nknobs_sec=4, nsec=8, **kw):
    for i_sec in np.arange(nsec)+1:
        a_right = i_sec
        a_left = np.mod(i_sec-2, nsec)+1
        mark_left = "e.dis_right.a{}".format(a_left)
        mark_right = "s.dis_left.a{}".format(a_right)
        for side, sgn, let, a, tw_cell_dis, marker in zip(
                ["LEFT", "RIGHT"], ["-"," "], 
                ["R","L"], [a_left, a_right], 
                [f"tw_cell_dis_{a_left}_sssr", f"tw_cell_dis_{a_right}_left"],
                [mark_left, mark_right]):
            myprint(print_sep(), **kw)
            tw_ip = "tw_ip{}".format(i_sec)
            tw0 = """betx = {0}->betx, bety = {0}->bety,
            alfx ={1}{0}->alfx, alfy ={1}{0}->alfy,
            dx = {0}->dx, dpx ={1}{0}->dpx,
            dy = {0}->dy, dpy ={1}{0}->dpy,
            mux=0, muy=0;""".format(tw_ip, sgn)
            list_var = ["vary, name=k1.s{}.{}{}, {}=0.;".format(
                i_sec, side[0], x, "lower" if x%2==1 else "upper") \
                        for x in np.arange(nknobs_sec)+1]
            list_var += ["vary, name=k1ds{}.a{}.{}, {}=0;".format(
                let, a, x, "lower" if x%2==0 else "upper") \
                        for x in np.arange(nknobs_ds)+1]
            vary = "\n".join(list_var)
            list_opt = ["{0} < {0}max_sec{1}*fac".format(x, i_sec) \
                        for x in ["betx", "bety"]]
            list_opt_dis = ["{0} < {0}max_dis{1}*fac".format(x, i_sec) \
                        for x in ["betx", "bety", "dx"]]
            list_opt_dis.append("dx > dxmin_dis{}*fac".format(i_sec))    
            list_constraint = [
                "constraint, range=#s/{}, {};".format(
                    marker, ", ".join(list_opt)),
                "constraint, range={}/#e, {};".format(
                    marker, ", ".join(list_opt_dis))
                ]
            for x in ["betx", "bety", "dx"]:
                list_constraint.append(
                    "constraint, range=#e, {0} = {1}->{0};".format(
                        x, tw_cell_dis))
            for x in ["alfx", "alfy", "dpx"]:
                list_constraint.append(
                    "constraint, range=#e, {0} ={2}{1}->{0};".format(
                        x, tw_cell_dis, sgn))
            constraint = "\n".join(list_constraint)
            myprint("""MATCH_{side}_SEC{sec}(THIN): MACRO = {{
                use, sequence = {side}_match_sec{sec};
                match, sequence = {side}_match_sec{sec}, 
                {tw0}
                {vary}
                {constraint}
                IF (THIN == 1) {{
                constraint, range=#e, mux=dqx_{side}_sec{sec}, 
                muy=dqy_{side}_sec{sec};    
                }};
                SIMPLEX,CALLS=1000,TOLERANCE=TOL_TAR;
                LMDIF,CALLS=2000,TOLERANCE=TOL_TAR;
                JACOBIAN,CALLS=100,TOLERANCE=TOL_TAR,STRATEGY=3, BISEC=3;
                SIMPLEX,CALLS=1000,TOLERANCE=TOL_TAR;
                LMDIF,CALLS=2000,TOLERANCE=TOL_TAR;
                ENDMATCH;
                    }};""".format(
                side=side, sec=i_sec, tw0=tw0, 
                vary=vary, constraint=constraint), **kw)

def macro_match_arc_ips(**kw):
    myprint(print_sep(), **kw)
    myprint("""MATCH_ARC_SEC(NUMSEC, THIN): MACRO = {
   IF (NB_CALL_MAX==0) {NB_CALL_MAX=8;}
   IF (TOL_TAR==0) {TOL_TAR=1E-12;}
      TAR_TMP=10E5;
      NB_CALL=0;
      WHILE (TAR_TMP > TOL_TAR && NB_CALL < NB_CALL_MAX)
      {
         NB_CALL=NB_CALL+1;
         fac = 2;
         EXEC, MATCH_LEFT_SECNUMSEC(THIN);
         fac = 1.5;
         EXEC, MATCH_LEFT_SECNUMSEC(THIN);
         fac = 1.2;
         EXEC, MATCH_LEFT_SECNUMSEC(THIN);
         fac = 1;
         EXEC, MATCH_LEFT_SECNUMSEC(THIN);
         TAR_TMP=TAR;
      }
      VALUE, TAR_TMP, NB_CALL, NB_CALL_MAX;
      TAR_TMP=10E5;
      NB_CALL=0;
      WHILE (TAR_TMP > TOL_TAR && NB_CALL < NB_CALL_MAX)
      {
         NB_CALL=NB_CALL+1;
         fac = 2;
         EXEC, MATCH_RIGHT_SECNUMSEC(THIN);
         fac = 1.5;
         EXEC, MATCH_RIGHT_SECNUMSEC(THIN);
         fac = 1.2;
         EXEC, MATCH_RIGHT_SECNUMSEC(THIN);
         fac = 1;
         EXEC, MATCH_RIGHT_SECNUMSEC(THIN);
         TAR_TMP=TAR;
      }
      VALUE, TAR_TMP, NB_CALL, NB_CALL_MAX;
        };""", **kw)

    myprint(print_sep(), **kw)
    myprint("MATCH_ARC_SEC_ALL(THIN): MACRO = {", **kw)
    for i_sec in np.arange(8)+1:
        myprint("exec, match_arc_sec({}, thin);".format(i_sec), **kw)
    myprint("};", **kw)

def macro_match_all_sections(**kw):
    myprint(print_sep(), **kw)
    myprint("MATCH_linear_HEB_RING(): MACRO = {", **kw)
    myprint("exec, match_cell_ips(mux_ins, muy_ins);", **kw)
    myprint("exec, match_cell_arcs();", **kw)
    myprint("exec, match_cell_dis();", **kw)
    myprint("exec, match_arc_dis_all();", **kw)
    myprint("exec, match_arc_sec_all(thin);", **kw)
    myprint("};", **kw)

def macro_save_tunes(nsec=8, **kw):
    myprint(print_sep(), **kw)
    myprint("save_tunes(): macro = {", **kw)
    myprint('exec, cycle_heb_ring("s.dis_right.a{}");'.format(nsec), **kw)
    myprint("use, sequence= fcc_heb;", **kw)
    myprint("twiss;", **kw)
    myprint("qx_tot = table(summ, q1); qy_tot = table(summ, q2);", **kw)
    list_ip = np.arange(nsec)+1
    list_left = np.mod(np.arange(nsec)-1, nsec)+1
    for sec, pos, list_num in zip(["ip", "left_dis", "right_dis"], 
                        ["ip", "s1.dis_right.a", "e1.dis_left.a"],
                        [list_ip, list_left, list_ip]):
        for i_num, num in enumerate(list_num):
            for let in ["x", "y"]:
                myprint("q{l}_{s}{m} = table(twiss, {pos}{n}, mu{l});".format(
                    l=let, s=sec, pos=pos, m=i_num+1, n=num), **kw)
    for num in np.arange(nsec)+1:
        for let in ["x", "y"]:
            myprint("dq{l}_left_sec{n} = q{l}_ip{n}-q{l}_left_dis{n};".format(
                l=let, n=num), **kw)
            myprint("dq{l}_right_sec{n} = q{l}_right_dis{n}-q{l}_ip{n};".format(
                l=let, n=num), **kw)
    myprint("};", **kw)

def macro_match_tune_sec(sec_tune = [3,7], nknobs_ds=6,**kw):
    nsec = len(sec_tune)
    myprint(print_sep(), **kw)
    myprint("match_tune_sec(): macro = {", **kw)
    myprint("exec, save_tunes();", **kw)
    myprint("thin = 1;", **kw)
    nfodo = "+".join([f"nfodo_insertion_{i}" for i in sec_tune]+[f"{nsec}*{nknobs_ds}"])
    myprint(f"nfodo_all = {nfodo};", **kw)
    myprint("if (round_tune==1) {", **kw)
    myprint("dqx = (qx_tar-qx_tot-round(qx_tar-qx_tot))/nfodo_all;", **kw)
    myprint("dqy = (qy_tar-qy_tot-round(qy_tar-qy_tot))/nfodo_all;", **kw)
    myprint("} else {", **kw)
    myprint("dqx = (qx_tar-qx_tot)/nfodo_all;", **kw)
    myprint("dqy = (qy_tar-qy_tot)/nfodo_all;", **kw)
    myprint("}", **kw)
    for sec in ["left", "right"]:
        for ip in sec_tune:
            for let in ["x", "y"]:
                myprint("dq{l}_{s}_sec{n} = dq{l}_{s}_sec{n}+dq{l}*(nfodo_insertion_{n}+{ds})/2;".format(
                    l=let, n=ip, s=sec, ds=nknobs_ds), **kw)
    myprint("mux_ins = mux_ins+dqx; muy_ins = muy_ins+dqy;", **kw)
    for ip in sec_tune:
        myprint("exec, match_cell_s({}, mux_ins, muy_ins);".format(ip), **kw)
    for ip in sec_tune:
        myprint("exec, match_arc_sec({}, 1);".format(ip), **kw)
    myprint("};", **kw)
    
def print_all_matching_macros(list_ip=np.arange(8)+1, sec_tune=[3,7],
                              nknobs_sec=4, nknobs_ds=6, nknobs_arc=6, 
                              nsec=8,
                            **kw):
    macro_save_ip(**kw)
    macro_save_ips(list_ip, **kw)
    macro_match_cell_ip(**kw)
    macro_match_cell_ips(list_ip, **kw)
    macro_save_cell_arc(nsec=nsec, **kw)
    macro_match_cell_arc(nsec=nsec, **kw)
    macro_save_cell_dis(nsec=nsec, **kw)
    macro_match_cell_dis(nsec=nsec, **kw)
    macro_match_arc_dis(nsec=nsec, i0=nknobs_ds+1, nknobs=nknobs_arc, **kw)
    macro_match_arc_ip(nsec=nsec, nknobs_ds=nknobs_ds, nknobs_sec=nknobs_sec,**kw)
    macro_match_arc_ips(**kw)
    macro_save_tunes(**kw)
    macro_match_tune_sec(sec_tune=sec_tune,nknobs_ds=nknobs_ds,**kw)
    macro_match_all_sections(**kw)
    macro_match_chrom(**kw)
    myprint(print_sep(), **kw)
    
if __name__ == "__main__":
    print_all_matching_macros()