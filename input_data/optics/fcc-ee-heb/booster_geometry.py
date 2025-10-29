# -*- coding: utf-8 -*-
"""
Created on Mon Jan 11 14:52:52 2021

@author: Achance
"""
import numpy as np

from matplotlib import pyplot as plt
from matplotlib import rc
from scipy.optimize import minimize
from scipy.interpolate import UnivariateSpline, interp1d
from copy import deepcopy

import yaml
import json
from pathlib import Path

from survey_file import SurveyFile

class RingGeometry(object):
    default_values = {
     "svy_file": None,
     "name_ip": ["IP.1", "FRF.2", "IP.3", "FRF.4", "IP.5", "FRF.6", "IP.7", "FRF.8"],
#     "theta_ip": [0.0149999528146, -0.000908369851096, 0.0149999528146, -0.000908369851096, 
#                  0.0149999528146, -0.000908369851096, 0.0149999528146, -0.000908369851096],
#     "theta_ip": [-0.0149999528146, 0, -0.0149999528146, 0, -0.0149999528146, 0, -0.0149999528146, 0],
#     "theta_ip": [0, -0.000908369851096, 0, -0.000908369851096, 0, -0.000908369851096, 0, -0.000908369851096],
     # "theta0_ip": [0e-3, 0.42470372e-3*2, 0, 0.42470372e-3*2, 0, 
     #               0.42470372e-3*2, 0, 0.42470372e-3*2],
     "theta0": 15e-3,
     "theta0_ip": [0]*8,
     "offset_ip": [-10, 0]*4,
     # "ds_ip_left": [2000, 100]*4,
     # "ds_ip_right": [1000, 100]*4,
     "ds_ip_left": [1500, 1500]*4,
     "ds_ip_right": [1500, 1500]*4,
     "l_dipole": 11.1,
     "ndip": 2,
     "dl_circ": -1,
     "ncells_arc": [164, 164]*4,
     "ncells_ds": [10]*8,
     "ds_dipoles": 0.65,
     "offset_allowed": 0.3,
     "l1_min": 1.6,
     "l1_max": 4,
     "separation": 150e-3,
     "var_angle": False,
     "symmetry": True,
     "same_ds": True
     }
    def __init__(self, svy_file, **kw):
        kw_def = dict(RingGeometry.default_values)
        for attr, val in kw_def.items():
            setattr(self, attr, val)
        self.survey = None
        self.load(svy_file, **kw)        

    def load(self, file_input=None, **kw):
        kw_def = dict(RingGeometry.default_values)
        file_input = np.array(file_input, ndmin=1)
        file_input = np.append(file_input, [dict(kw)])
        for fin in file_input:
            if fin is None:
                data = {}
            elif isinstance(fin, dict):
                data = fin
            elif Path(fin).exists():
                try:
                    with open(fin, "r") as f:
                        data = json.load(f)
                        print(f"Load json file {fin}")
                except:
                    try:
                        with open(fin, "r") as f:
                            data = yaml.safe_load(f)
                            print(f"Load yaml file {fin}")
                    except:
                        try:
                            data = {}
                            self.svy_file = SurveyFile(fin)
                        except:                        
                            raise ValueError(f"{fin} is an invalid file")    
            for attr, val in data.items():
                if attr == "svy_file":
                    print(val)
                    self.svy_file =   SurveyFile(val)
                elif attr in kw_def:
                    setattr(self, attr, val)
                else:
                    raise KeyError("{} is an invalid key value".format(attr))  
        if self.svy_file is None:
            raise ValueError("There is no svy file implemented")
        self.n_ip = len(self.name_ip)
        for key, dtype in zip(
                ['theta0_ip', 'ncells_arc', 'ncells_ds', 
                 'ds_ip_left', 'ds_ip_right'],
                [float, int, int, float, float]):
            a = np.zeros((self.n_ip), dtype=dtype)
            a[:] = getattr(self, key)
            setattr(self, key, a)
        for key, dtype in zip(
                ['theta0', 'l_dipole', 'ndip', "dl_circ",
                 'ds_dipoles', 'offset_allowed', 'l1_min', 'l1_max',
                 'var_angle', 'symmetry', 'same_ds'],
                [float, float, int, float, float, float, float, float, bool, bool, bool]):
            a = dtype(getattr(self, key))
            setattr(self, key, a)
        self.tot_length = self.svy_file.length + self.dl_circ
        self.fac_length = 1.+self.dl_circ/self.svy_file.length
        self.init_geom()
        self.calc_geom()
    
    def revert(self):
        self.svy_file1 = deepcopy(self.svy_file)
        self.svy_file2 = deepcopy(self.svy_file)
        self.svy_file2.revert()
        ss2_ref, ind2 = np.unique(self.svy_file2.data["s"], return_index=True)
        xx = self.svy_file2.data["x"][ind2]
        zz = self.svy_file2.data["z"][ind2]
        th = self.svy_file2.data["theta"][ind2]
        fx = interp1d(ss2_ref, xx)
        fz = interp1d(ss2_ref, zz)
        fth = interp1d(ss2_ref, th)
        xx = self.svy_file1.data["x"]
        zz = self.svy_file1.data["z"]
        th = self.svy_file1.data["theta"]
        ss = self.svy_file1.data["s"]
        self.svy_file.data["x"] = 0.5*(xx + fx(ss))
        self.svy_file.data["z"] = 0.5*(zz + fz(ss))
        self.svy_file.data["theta"] = 0.5*(th + fth(ss))
        self.svy_file.data["theta"] -= self.svy_file.data["theta"][0]

    def init_geom(self):
        self.svy_file.set_start(self.name_ip[0], theta0=self.theta0)
        if self.symmetry:
            self.revert()
        self.n_ip = len(self.name_ip)
        self.elem_ip = [self.svy_file[ip] for ip in self.name_ip]
        self.pos_ip = np.array([elem["s"] for elem in self.elem_ip])
        self.L_ip_right_ref = np.zeros(self.n_ip)
        self.L_ip_left_ref = np.zeros(self.n_ip)
        self.rho_ref = np.zeros(self.n_ip)
        self.L_ip_right = np.zeros(self.n_ip)
        self.L_ip_left = np.zeros(self.n_ip)
        self.l1_arc = np.zeros(self.n_ip)        
        self.l1_ds_left = np.zeros(self.n_ip)
        self.l1_ds_right = np.zeros(self.n_ip)
        self.th_dipole = np.zeros(self.n_ip)
        self.dx_ip = np.zeros(self.n_ip)
        self.dz_ip = np.zeros(self.n_ip)
        self.x_ip = np.zeros(self.n_ip)
        self.z_ip = np.zeros(self.n_ip)
        self.ltot_ip  = np.zeros(self.n_ip)
        self.fac_theta = np.sign(self.elem_ip[1]["theta"]-self.elem_ip[0]["theta"])
        for n in np.arange(self.n_ip):
            elem = self.elem_ip[n]
            th = elem["theta"]-self.theta0_ip[n]
            self.dx_ip[n] = self.offset_ip[n]*np.cos(th)
            self.dz_ip[n] = -self.offset_ip[n]*np.sin(th)
            self.x_ip[n] = elem["x"] + self.dx_ip[n]
            self.z_ip[n] = elem["z"] + self.dz_ip[n]
        self.theta_ip = np.array(self.theta0_ip)
        self.ltot_ip[:-1] = self.fac_length*(self.pos_ip[1:]-self.pos_ip[:-1])
        self.ltot_ip[-1] = self.tot_length-self.fac_length*self.pos_ip[-1]
        self.init_mask()
            
    def calc_geom(self): 
        for n1 in np.arange(self.n_ip):
            nc = self.ncells_arc[n1]
            nc_ds = self.ncells_ds[n1]
            ltot = self.ltot_ip[n1]
            n2 = np.mod(n1+1, self.n_ip)
            offset = 0.
            if n1 == self.n_ip-1:
                offset = 2*np.pi*self.fac_theta
            elem1 = self.elem_ip[n1]
            x1 = self.x_ip[n1]
            z1 = self.z_ip[n1]
            th1 = elem1["theta"]+self.theta_ip[n1]
            c1, s1 = np.cos(th1), np.sin(th1)
            elem2 = self.elem_ip[n2]
            x2 = self.x_ip[n2]
            z2 = self.z_ip[n2]
            th2 = elem2["theta"]+self.theta_ip[n2]+offset
            c2, s2 = np.cos(th2), np.sin(th2)   
            a = [[c1, c2, s2-s1], [s1, s2, c1-c2],[1, 1, th2-th1]]
            b = [z2-z1, x2-x1, ltot]
            print(x1, z1, th1, x2, z2, th2)
            l1, L2, rho = np.linalg.solve(a, b)
            self.L_ip_right_ref[n1] = l1
            self.L_ip_left_ref[n2] = L2
            self.rho_ref[n1] = -rho

            Lleft, Lright, l1, theta_d = self.calc_pos_end_(
                th1, th2, z2-z1, x2-x1, ltot, 
                nc+2*nc_ds, 0, 0, 0)
            self.L_ip_right[n1] = Lleft
            self.L_ip_left[n2] = Lright
            self.l1_arc[n1] = l1
            self.th_dipole[n1] = theta_d
        self.l1_ds_left = np.array(self.l1_arc)
        self.l1_ds_right = np.array(self.l1_arc)
        if self.var_angle:
            x0 = np.zeros(3*self.n_ip)
            x0[::3] = self.l1_ds_left
            x0[1::3] = self.l1_ds_right
            x0[2::3] = self.theta_ip*1000
            bounds = np.zeros((3*self.n_ip, 2))
            bounds[::3, 0] = self.l1_min
            bounds[1::3, 0] = self.l1_min
            bounds[2::3, 0] = -np.pi*0.5e3
            bounds[::3, 1] = self.l1_max
            bounds[1::3, 1] = self.l1_max
            bounds[2::3, 1] = np.pi*0.5e3
        elif self.same_ds:
            x0 = self.l1_ds_left
            bounds = np.zeros((self.n_ip, 2))
            bounds[:, 0] = self.l1_min
            bounds[:, 1] = self.l1_max
        else:
            x0 = np.zeros(2*self.n_ip)
            x0[::2] = self.l1_ds_left
            x0[1::2] = self.l1_ds_right
            bounds = np.zeros((2*self.n_ip, 2))
            bounds[::2, 0] = self.l1_min
            bounds[1::2, 0] = self.l1_min
            bounds[::2, 1] = self.l1_max
            bounds[1::2, 1] = self.l1_max            
        print("x0", x0)
        print(self.penalty_geom(x0))
        x1 = minimize(self.penalty_geom, x0, method='L-BFGS-B', bounds=bounds,
                      options={"ftol":1e-8})#bounds=[(1,4)]*len(x0), tol=1e-5)
        print("x1", x1)
        print(self.penalty_geom(x1.x))
        self.lc_ds_left = 2*(2*self.l1_ds_left+self.ndip*self.l_dipole+(self.ndip-1)*self.ds_dipoles)
        self.lc_ds_right = 2*(2*self.l1_ds_right+self.ndip*self.l_dipole+(self.ndip-1)*self.ds_dipoles)
        self.lc_arc = 2*(2*self.l1_arc+self.ndip*self.l_dipole+(self.ndip-1)*self.ds_dipoles)
        self.l_sec = self.L_ip_right+self.L_ip_left
        self.make_survey()
    
    def init_mask(self):        
        s = self.svy_file["s"]
        m = np.ones_like(s, dtype=bool)
        for ip, ds_left, ds_right in zip(self.name_ip, self.ds_ip_left, self.ds_ip_right):
            elem = self.svy_file[ip]
            s0 = elem["s"]
            m = np.bitwise_and(m, np.mod(s-s0, self.svy_file.length)>ds_right)
            m = np.bitwise_and(m, np.mod(s0-s, self.svy_file.length)>ds_left)
        self.mask_arc = m
        return m
    
    def penalty_geom(self, x0):
        if self.var_angle:
            self.l1_ds_left = x0[::3]
            self.l1_ds_right = x0[1::3]
            self.theta_ip = x0[2::3]/1000
        elif self.same_ds:
            self.l1_ds_left = x0
        else:
            self.l1_ds_left = x0[::2]
            self.l1_ds_right = x0[1::2]
        for n1 in np.arange(self.n_ip):
            n2 = np.mod(n1+1, self.n_ip)
            offset = 0.
            if n1 == self.n_ip-1:
                offset = 2*np.pi*self.fac_theta
            elem1 = self.elem_ip[n1]
            elem2 = self.elem_ip[n2]
            th1 = elem1["theta"]+self.theta_ip[n1]
            th2 = elem2["theta"]+self.theta_ip[n2]+offset
            x1 = self.x_ip[n1]
            x2 = self.x_ip[n2]
            z1 = self.z_ip[n1]
            z2 = self.z_ip[n2]
            nc = self.ncells_arc[n1]
            nc_ds = self.ncells_ds[n1]
            ltot = self.ltot_ip[n1]
            l1_left = self.l1_ds_left[n1]
            l1_right = self.l1_ds_right[n1]

            Lleft, Lright, l1, theta_d = self.calc_pos_end_(
                th1, th2, z2-z1, x2-x1, ltot, 
                nc, nc_ds, l1_left, l1_right)
            self.L_ip_right[n1] = Lleft
            self.L_ip_left[n2] = Lright
            self.l1_arc[n1] = l1
            self.th_dipole[n1] = theta_d        
        # th, spl0, spl1, spl2 = self.polar_diff()
        self.make_survey()
        th, spl0 = self.polar_diff()
        diff = spl0[self.mask_arc]
        # diff = np.where(np.abs(diff)<self.offset_allowed, 0, np.abs(diff)-self.offset_allowed)
        # diff = np.tanh(diff/self.offset_allowed)
        pen = np.mean(diff**2)
        print("pen", np.sqrt(pen))
        return pen

    def calc_pos_end_(self, theta0, theta1, dx, dz, ltot, nc, nc_ds, 
                      l_ds1, l_ds2):
        theta_c = (theta1-theta0)/2/(2*nc_ds+nc)
        theta_d = theta_c/self.ndip
        rho_d = self.l_dipole/theta_d
        mat_z = np.array(
            [np.exp(1j*theta0), np.exp(1j*theta1), 
             2*np.exp(0.5j*(theta1+theta0))*np.sin(nc*theta_c)/np.tan(theta_c/2),
             -1j*(np.exp(1j*theta1)-np.exp(1j*theta0)), 
             2*np.exp(1j*(nc_ds*theta_c+theta0))*np.sin(nc_ds*theta_c)/np.tan(theta_c/2),
             2*np.exp(1j*(-nc_ds*theta_c+theta1))*np.sin(nc_ds*theta_c)/np.tan(theta_c/2),
             0.5j*(np.exp(1j*theta1)-np.exp(1j*theta0))*(1./np.tan(theta_c/2)-1/np.tan(theta_c/2/self.ndip))
             ], dtype=complex)
        mat_r = np.real(mat_z)
        mat_i = np.imag(mat_z)
        a = np.array([mat_r[:3], mat_i[:3], [1., 1, 4*nc]])
        b = np.array([dx-mat_r[3]*rho_d-mat_r[4]*l_ds1-mat_r[5]*l_ds2-mat_r[6]*self.ds_dipoles, 
             dz-mat_i[3]*rho_d-mat_i[4]*l_ds1-mat_i[5]*l_ds2-mat_i[6]*self.ds_dipoles, 
             ltot-2*(2*nc_ds+nc)*(self.ndip*self.l_dipole+(self.ndip-1)*self.ds_dipoles)-4*nc_ds*(l_ds1+l_ds2)
             ])
        Lleft, Lright, l_ds = np.linalg.solve(a, b)
        return(Lleft, Lright, l_ds, theta_d)

    def cell_survey(self, th, l1, ndip):
        pos_cell = [[0.,0.]]
        x1 = l1; y1 = 0.
        pos_cell.append([x1, y1])
        rho = self.l_dipole/(2*np.sin(th/2))
        rho = self.l_dipole/th
        fac = rho*2*np.sin(th/2)
        for k in np.arange(ndip):
            x1 += fac*np.cos((k+0.5)*th)
            y1 += fac*np.sin((k+0.5)*th)
            pos_cell.append([x1, y1])
            if (k == ndip-1):
                ldd = l1
            else:
                ldd = self.ds_dipoles
            x1 += ldd*np.cos((k+1)*th)
            y1 += ldd*np.sin((k+1)*th)
            pos_cell.append([x1, y1])
        return np.array(pos_cell)

    def make_survey(self):
        def rot_survey(cell, theta):
            c1 = np.cos(theta); s1 = np.sin(theta)
            mat = np.array([[c1, s1], [-s1, c1]])
            mycell = np.dot(np.asarray(cell), mat)
            return mycell
        def rep_cell(cell, th_cell, ncells):
            pos_cell = [[0,0]]
            x1 = 0; y1=0;
            for k in np.arange(ncells):
                mycell = rot_survey(cell, k*th_cell)
                mycell[:, 0] += x1
                mycell[:, 1] += y1
                pos_cell.extend(mycell.tolist())
                x1, y1 = mycell[-1, :]
            return np.array(pos_cell) 
        def arc_survey(thd, l1_ds_arc, l1_arc, l2_ds_arc, ncells_arc, ncells_ds):
            ndip_cell_ds = self.ndip
            ndip_cell_arc = self.ndip
            cell_ds = self.cell_survey(thd, l1_ds_arc, ndip_cell_ds)
            cell_arc = self.cell_survey(thd, l1_arc, ndip_cell_arc)
            cell_ds2 = self.cell_survey(thd, l2_ds_arc, ndip_cell_ds)
            tot_th_ds = ndip_cell_ds*thd
            tot_th = ndip_cell_arc*thd
            latt_ds = np.array(rep_cell(cell_ds, tot_th_ds, 2*ncells_ds))
            latt_arc = np.array(rep_cell(cell_arc, tot_th, 2*ncells_arc))
            latt_ds2 = np.array(rep_cell(cell_ds2, tot_th_ds, 2*ncells_ds))
            tot_th_ds *= 2*ncells_ds
            tot_th *= 2*ncells_arc
            pos_cell = latt_ds.tolist()
            x1, y1 = latt_ds[-1, :]
            cell_loc = rot_survey(latt_arc, tot_th_ds)
            cell_loc[:, 0] += x1
            cell_loc[:, 1] += y1
            pos_cell.extend(cell_loc.tolist())
            x1, y1 = cell_loc[-1, :]
            cell_loc = rot_survey(latt_ds2, tot_th_ds+tot_th)
            cell_loc[:, 0] += x1
            cell_loc[:, 1] += y1
            pos_cell.extend(cell_loc.tolist())
            return np.array(pos_cell)     
        x1 = self.x_ip[0]; 
        z1 = self.z_ip[0]        
        pos_survey = [[z1, x1]]        
        th_loc = self.theta_ip[0]
        cell_loc = [z1, x1]
        for n1 in np.arange(self.n_ip):
            n2 = np.mod(n1+1, self.n_ip)
            l_left = self.L_ip_left[n2]
            l_right = self.L_ip_right[n1]
            l1_l = self.l1_ds_left[n1]
            l1 = self.l1_arc[n1]
            l1_r = self.l1_ds_right[n1]
            th_d = self.th_dipole[n1]
            nc = self.ncells_arc[n1]
            nc_ds = self.ncells_ds[n1]
            arc = arc_survey(th_d, l1_l, l1, l1_r, nc, nc_ds)
                
            list_l = np.arange(0, l_right, 20.)
            c1, s1 = np.cos(th_loc), np.sin(th_loc)
            pos_survey.extend([[z1+l1*c1, x1+l1*s1] for l1 in list_l])
            z1 += l_right*c1
            x1 += l_right*s1
            pos_survey.append([z1, x1])
            cell_loc = rot_survey(arc, th_loc)
            cell_loc[:, 0] += z1
            cell_loc[:, 1] += x1
            z1, x1 = cell_loc[-1, :]
            pos_survey.extend(cell_loc.tolist())
            th_loc += (nc+2*nc_ds)*th_d*self.ndip*2
            list_l = np.arange(0, l_left, 20.)
            c1, s1 = np.cos(th_loc), np.sin(th_loc)
            pos_survey.extend([[z1+l1*c1, x1+l1*s1] for l1 in list_l])
            z1 += l_left*c1
            x1 += l_left*s1
            pos_survey.append([z1, x1])
        pos_survey.append([self.z_ip[0],self.x_ip[0]])
        self.survey = np.array(pos_survey)
        return self.survey 

    def polar_diff(self, survey=None, exact=True):
        if survey is None:
            if self.survey is None: self.make_survey()
            survey = self.survey
        if exact: return self.svy_file.diff_survey(survey)
        pos_calc = survey
        x_ref = np.array(pos_calc[:, 0])
        y_ref = np.array(pos_calc[:, 1])
        #self.svy_file.set_start("E.DIS.LA.H1")
#        self.svy_file.set_start("IPA")
        x = np.array(self.svy_file["z"])
        y = np.array(self.svy_file["x"])
        # th = -self.fac_theta*self.svy_file.data["theta"]
        # x_ave = 0.5*(x.min()+x.max())
        # y_ave = 0.5*(y.min()+y.max())
        # x_ave = x.mean()
        # y_ave = y.mean()
        x_ave = np.mean([elem["z"] for elem in self.elem_ip])
        y_ave = np.mean([elem["x"] for elem in self.elem_ip])
        x -= x_ave
        y -= y_ave
        r = np.sqrt(x*x+y*y)
        th = np.arccos(x/r)*np.sign(y)
        th0 = th[0]
        th = np.mod(th-th0, 2*np.pi)
        val = np.argsort(th)
        th = th[val]
        r = r[val]
        x_ref -= x_ave
        y_ref -= y_ave#-0.125e-3
        def spline(delta=0.):
            x1_ref = x_ref#-delta*np.sin(th_ref)
            y1_ref = y_ref#+delta*np.cos(th_ref)
            r1_ref = np.sqrt(x1_ref*x1_ref+y1_ref*y1_ref)
            th1_ref = np.arccos(x1_ref/r1_ref)*np.sign(y1_ref)
            th1_ref = np.mod(th1_ref-th1_ref[0], 2*np.pi)
            th1_ref[-1] -= 2*np.pi*self.fac_theta
            val = np.argsort(th1_ref)
            th1_ref = th1_ref[val]
            r1_ref = r1_ref[val]
            th1_ref, ind = np.unique(th1_ref, return_index=True)
            r1_ref = r1_ref[ind]
        #    return UnivariateSpline(th1_ref, r1_ref, s=0)
            return interp1d(th1_ref, r1_ref)
        spl0 = spline()
        # spl1 = spline( 0.5*self.separation)
        # spl2 = spline(-0.5*self.separation)
        # return th, r-spl0(th), r-spl1(th), r-spl2(th)
        return self.svy_file["s"], spl0(th)-r

    def plot_svy(self, xlims=(None, None), ylims=(None, None), polar=False,
                 exact=True,
                 verbose=False, file_out=None):
        fig = plt.figure()
        ax = fig.add_subplot(111)
        pos_calc = self.make_survey()
        x = pos_calc[:, 0]*1e-3
        y = pos_calc[:, 1]*1e-3
        #self.svy_file.set_start("E.DIS.LA.H1")
#        self.svy_file.set_start("IPA")
        x_ref = self.svy_file.data["z"]*1e-3
        y_ref = self.svy_file.data["x"]*1e-3
        if not polar:
            ax.set_xlabel("Z [km]")
            ax.set_ylabel("X [km]")
            ax.plot(x, y, "r-")
            ax.plot(x_ref, y_ref, "k-")
            if self.symmetry:
                x1_ref = self.svy_file1.data["z"]*1e-3
                y1_ref = self.svy_file1.data["x"]*1e-3
                x2_ref = self.svy_file2.data["z"]*1e-3
                y2_ref = self.svy_file2.data["x"]*1e-3
                ax.plot(x1_ref, y1_ref, "g--")
                ax.plot(x2_ref, y2_ref, "b--")
        else:
            ax.set_xlabel(r"$s$ [km]")
            ax.set_ylabel(r"$\Delta r$ [mm]")
            # th, spl0, spl1, spl2 = self.polar_diff()
            s, spl0 = self.polar_diff(exact=exact)
            ax.plot(s*1e-3, spl0*1e3, "r-", alpha=0.5)
            # ax.plot(th/np.pi, spl1*1e3, "b-", alpha=0.5)
            # ax.plot(th/np.pi, spl2*1e3, "g-", alpha=0.5)
            ax.axhline(0, ls="--", color="k")
            ax.axhline(self.offset_allowed*1e3, ls="-.", color="g")
            ax.axhline(-self.offset_allowed*1e3, ls="-.", color="g")
#            ax.plot(th_ref[val]/np.pi, r_ref[val], "b-")            
        ax.set_xlim(xlims)
        ax.set_ylim(ylims)
        if file_out is not None: 
            plt.savefig(file_out)
        else:
            plt.show()
        plt.close('all')    
            
if __name__ == "__main__":
    import argparse
    rc("figure", dpi=200)
    rc("legend", columnspacing=1.2, handletextpad=0.4, 
       handlelength=2, labelspacing=0.4, borderaxespad=0.4)

    parser = argparse.ArgumentParser()
    parser.add_argument('file_input', nargs='?', type=str, default=None,
                        help="the input file")
    parser.add_argument("-n", "--noPlot", action="store_true",  default=False,  help="don't show plots")
    parser.add_argument("-s", "--savePlot", action="store_true",    help="don't save plots")

    plot_enable = True      # plot graphs
    plot_save   = False      # save graphs   
    
    for key, val in RingGeometry.default_values.items():
        parser.add_argument("--"+key, type=type(val))
       
    args = parser.parse_args()
    kw = dict()
    file_input = None
    for key, val in vars(args).items():
        if key == "file_input":
            file_input = val
        elif key == "noPlot":
            plot_enable = not args.noPlot
        elif key == "savePlot":
            plot_save = args.savePlot
        elif val is not None: 
            kw[key] = val

    geom = RingGeometry(file_input, **kw)
    if plot_enable:
        if plot_save:
            geom.plot_svy(file_out="survey.png")
            geom.plot_svy(polar=True, file_out="survey_diff.png")
        else:
            geom.plot_svy()
            geom.plot_svy(xlims=(-2,2),ylims=(-30e-3,10e-3))
            geom.plot_svy(polar=True)
    geom.print_all()
    
    # # filein = "FCCee_4IPs_test.svy"
    # # geom = RingGeometry(filein, 172, 172, 10,
    # #                list_lss = ["A", "C",  "E", "G"],
    # #                list_ess = ["B", "D", "F", "H"],
    # #                list_sar = ["AB", "DE", "EF", "HA"],
    # #                list_lar = ["BC", "CD",  "FG", "GH"],
    # #                dl_circ= 0.00047401537085534073*8, separation = 250e-6
    # #                )
    # # geom.plot_svy(polar=True, xlims=[0,2])
    # filein = "FCCee_4IPs_PA31-1.0.svy"
    # geom = RingGeometry(filein, 164, 164, 10,
    #                list_lss = ["A", "C",  "E", "G"],
    #                list_ess = ["B", "D", "F", "H"],
    #                list_sar = ["AB", "DE", "EF", "HA"],
    #                list_lar = ["BC", "CD",  "FG", "GH"],
    #                dl_circ= 0.4135e-3*8, separation = 250e-6
    #                )
    # geom.plot_svy()
    # geom.plot_svy(ylims=[0, 0.002], xlims=[0,2])
    # geom.plot_svy(polar=True, xlims=[0,2])
    # # fileinp = Path(r"C:\01_Projets\02_EnCours\Collisionneurs\FCC\hh\ring_generate\fcc_hh_250mm")
    # # geom = RingGeometry(fileinp / "fcc_hh_250mm_000_ring.svy", 
    # #                     58, 288, 10)
    # exit

    
    
        