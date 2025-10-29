# -*- coding: utf-8 -*-
"""
Created on Mon Jan 11 11:52:28 2021

Class to import a svy file
@author: Achance
"""

import numpy as np
from pathlib import Path
from itertools import cycle
from matplotlib import pyplot as plt
from matplotlib import rc
from copy import copy, deepcopy

class TfsFile(object):
    colors = {"BEND": "white", "QUADRUPOLE": "red", "SEXTUPOLE": "blue", "RFCAVITY": "gray", "KICKER": "green"} 
    edge_colors={"BEND": "black", "QUADRUPOLE": "black", "SEXTUPOLE": "blue", "RFCAVITY": "gray", "KICKER": "green"}
    
    def __init__(self, filename, start=None, centre=None, **kw):
        self.load(filename, centre=centre)
        self.set_start(elem=start, **kw)
        
    def load(self, filename, centre=None):
        if isinstance(filename, np.ndarray):
            self.file_input = None
            self.keys = filename.dtype.names
            self.data = np.array(filename)
            if "s" in self.keys:
                self.length = self.data["s"][-1]
            else:
                self.length = 0
            return
        assert isinstance(filename, (str, Path)),\
            "{} is not a file path".format(filename)
        with open(filename, "r") as fin:
            self.params = {}
            car = ""
            n_lin = 0
            while (car != "*"):
                line = fin.readline().strip()
                if len(line)>0: car = line[0]
                if car == "@":
                    keys = line.split()[1:]
                    param = keys[0].lower()
                    dt = keys[1]
                    if dt[-1] == "s":
                        self.params[param] = keys[-1]
                    elif dt[-1] == "d":
                        self.params[param] = int(keys[-1])
                    else:
                        self.params[param] = float(keys[-1])                        
                n_lin += 1
            keys = line.split()[1:]
            types = fin.readline().split()[1:]
            n_lin += 1
            my_type = []
            for key, dt in zip(keys, types):
                if (dt == "%s"):
                    my_type.append((key.lower(), '<U50'))
                elif (dt == "%d"):
                    my_type.append((key.lower(), int))
                else:
                    my_type.append((key.lower(), float))
        self.file_input = filename
        self.keys = [x for x,y in my_type]
        self.data = np.loadtxt(filename, dtype=my_type, skiprows=n_lin)
        if "s" in self.keys:
            self.length = self.data["s"][-1]
        else:
            self.length = 0
        if centre is not None:
            self.centre = centre
        elif (("s" in self.keys) and ("l" in self.keys)):
            i0 = np.argwhere(self.data["l"] > 0)[0]
            self.centre = (self.data["s"][i0]/self.data["l"][i0] < 0.75)
            print(self.centre, i0, self.data["s"][i0], self.data["l"][i0])
        else:
            self.centre = False

    def make_centre(self):
        if not self.centre:
            print("make centre")
            for key in self.keys:
                x0 = self.data[key][0]
                if ((key != "l") and (type(x0) == np.float64)):
                    self.data[key][1:] = 0.5*(self.data[key][1:]+self.data[key][:-1])
            self.centre = True

    def __getitem__(self, elem):
        if isinstance(elem, (int, slice)):
            return self.data[elem]
        elif not isinstance(elem, str):
            return None
        elif elem in self.keys:
            return self.data[elem]
        elif ("name" in self.keys):
            name = '"{}"'.format(elem.lower().strip('"'))
            list_names = np.array([x.lower() for x in self.data["name"]])
            if name in list_names:
                return self.data[list_names == name][0]
        return None

    def __copy__(self):
        cls = self.__class__
        result = cls.__new__(cls)
        result.__dict__.update(self.__dict__)
        return result

    def __deepcopy__(self, memo):
        cls = self.__class__
        result = cls.__new__(cls)
        memo[id(self)] = result
        for k, v in self.__dict__.items():
            setattr(result, k, deepcopy(v, memo))
        return result

    def take(self, elem1, elem2):
        ind0 = 0; ind1 = len(self.data)-1
        if isinstance(elem1, int):
            ind0 = elem1
        elif (isinstance(elem1, str)) and ("name" in self.keys):
            name = '"{}"'.format(elem1.lower().strip('"'))
            list_names = np.array([x.lower() for x in self.data["name"]])
            if name in list_names:
                ind0 = np.argwhere(list_names == name)[0, 0]
        if isinstance(elem2, int):
            ind1 = elem2
        elif (isinstance(elem2, str)) and ("name" in self.keys):
            name = '"{}"'.format(elem2.lower().strip('"'))
            list_names = np.array([x.lower() for x in self.data["name"]])
            if name in list_names:
                ind1 = np.argwhere(list_names == name)[0, 0]
        return self.data[ind0:ind1+1]
        
    def set_start(self, elem=None, s0=0, x0=0, y0=0, z0=0, theta0=0, 
                  phi0=0, psi0=0):
        ind0= 0
        coord0 = {
            "s": 0, 
            "x": x0, "y": y0, "z": z0, 
            "theta": theta0, "phi": phi0, "psi":psi0
            }
        coordi = {
            "s": s0, "x": 0, "y": 0, "z": 0, "theta": 0, "phi": 0, "psi":0
            }
        if (elem is not None) and ("name" in self.keys):
            name = '"{}"'.format(elem.lower().strip('"'))
            list_names = np.array([x.lower() for x in self.data["name"]])
            if name in list_names:
                ind0 = np.argwhere(list_names == name)[0, 0]
                for key in self.keys:
                    coordi[key] = self.data[ind0][key]
        elif ("s" in self.keys) and (s0 < self.length):
            ind0 = np.searchsorted(self.data["s"], s0)
        else:
            ind0 = 0
            
        if ("s" in self.keys): 
            self.data["s"][:ind0] += self.length-coordi["s"]
            self.data["s"][ind0:] -= coordi["s"]
        # self.data = np.roll(self.data, -ind0)
        self.data[:-1] = np.roll(self.data[:-1], -ind0)
        if ("s" in self.keys): 
            self.data["s"][-1] = self.data["s"][0] + self.length

    def revert(self):
        if "s" in self.keys:
            self.data["s"] = self.length - self.data["s"]
        if "alfx" in self.keys:
            self.data["alfx"] *= -1
        if "alfy" in self.keys:
            self.data["alfy"] *= -1
        self.data = np.sort(self.data, order="s")
            

    def plot_lattice(self, ymin=0, ymax=1, ax=None, centre=True,  
                     colors = {}, edge_colors={}, **kw):
        """
        Plots the lattice
        tab_input : table containing the different elements (from Twiss)
        ax : graph on which to plot the lattice (matplotlib object)
        ymin, ymax :boundary values for the graphics
        """
        c = dict(TfsFile.colors)
        c.update(colors)
        colors = dict(c)
        c = dict(TfsFile.edge_colors)
        c.update(edge_colors)
        edge_colors = dict(c)
        to_show = False
        if ax is None: 
            fig, ax = plt.subplots()
            to_show = True
        h1 = (ymax-ymin)*0.05
        h2 = (ymax-ymin)*0.07
        h3 = (ymax-ymin)*0.03
        if centre:
            tabx_lens = np.array([0,1,1,0.5,0])-0.5
            tabx_dip = np.array([0,1,1,0])-0.5
        else:
            tabx_lens = np.array([0,1,1,0.5,0])-1
            tabx_dip = np.array([0,1,1,0])-1
        taby_f = np.array([0,0,h1,h2,h1]) +0.5*(ymax+ymin)
        taby_d = np.array([0,0,-h1,-h3,-h1]) +0.5*(ymax+ymin)
        taby_dip = np.array([-h1,-h1,h1,h1]) +0.5*(ymax+ymin)
        taby_cav1 = np.array([0.25*h2,0.25*h2,h2,h2]) +0.5*(ymax+ymin)
        taby_cav2 = np.array([-0.25*h2,-0.25*h2,-h2,-h2]) +0.5*(ymax+ymin)
        for elem in self.data:
            sloc = elem['s']
            name = elem['keyword']
            if (name == '"RBEND"') or (name == '"SBEND"'):
                key = "BEND"
                ax.fill(sloc+elem['l']*tabx_dip, taby_dip, 
                        facecolor=colors[key], edgecolor=edge_colors[key], 
                        **kw)
            elif (name == '"QUADRUPOLE"'):
                key = "QUADRUPOLE"
                if(elem['k1l']>0):
                    ax.fill(sloc+elem['l']*tabx_lens, taby_f, 
                        facecolor=colors[key], edgecolor=edge_colors[key], 
                        **kw)
                else:
                    ax.fill(sloc+elem['l']*tabx_lens, taby_d, 
                        facecolor=colors[key], edgecolor=edge_colors[key], 
                        **kw)
            elif (name == '"SEXTUPOLE"'):
                key = "SEXTUPOLE"
                if(elem['k2l']>0):
                    ax.fill(sloc+elem['l']*tabx_lens, taby_f, 
                        colors[key], **kw)
                else:
                    ax.fill(sloc+elem['l']*tabx_lens, taby_d, 
                        colors[key], **kw)
            elif (name == '"RFCAVITY"'):
                key = "RFCAVITY"
                ax.fill(sloc+elem['l']*tabx_dip,taby_cav1, colors[key], **kw)
                ax.fill(sloc+elem['l']*tabx_dip,taby_cav2, colors[key], **kw)
            elif (name == '"TKICKER"'):
                key = "KICKER"
                ax.fill(sloc+elem['l']*tabx_dip,taby_dip, colors[key], **kw)
                ax.fill(sloc+elem['l']*tabx_dip,taby_dip, colors[key], **kw)

        if to_show:
            plt.show()
            plt.close()

    def plot(self, start=None, end=None, centre=True, 
             xmin=None, xmax=None, ymin=0, ymax=None, ymin2=None, ymax2=None,
             file_out=None,
             xtit="s [m]",ytit1=r"$\beta$ [m]", ytit2="Dispersion [m]",
             y1=[('betx',r"$\beta_x$"),('bety',r"$\beta_y$")],
             y2=[('dx',"$D_x$"),('y',"$D_y$")],
             lines=['r-','b-','g-','c-'], symmetric=False, loc="upper left",
             list_elem=[], **kw):
        """
        Plots the optics functions from a tfs file
    
        Inputs:
        name_tfs : tfs file name
        xmin, xmax, ymin, ymax : boundary values for the axes (None --> automatic values)
        file_out : ouput file name (if None, the plot is displayed instead)
        start : name of the first element for the plot (None-->1st element of the file)
        end : name of the last element for the plot (None-->last element of the file)
        """
        if y2 is None: y2=[]
        #assert (not isinstance(y1,list) and not isinstance(y1,np.ndarray)), "y1 is not a list"
        #assert (not isinstance(y2,list) and not isinstance(y2,np.ndarray)), "y2 is not a list"
        #assert len(y1)==0, "No values to plot"
        elem0 = self.data["name"][0]
        self.set_start(start)
        tab_input = self.take(start, end)
    
        linecycler = cycle(lines)
        y1 = [(lambda x: x if (len(x)>1 and isinstance(x,tuple)) \
               else (x,x))(key) for key in y1]
    
        if (xmin is None): xmin = 0
        if (xmax is None): xmax = tab_input['s'].max()
        if (ymin is None):
            ymin=1e10
            for key in y1:
                ymin = min(ymin, tab_input[key[0]].min())
            ymin -= 0.05*np.abs(ymin)
        if (ymax is None):
            ymax = -1e10
            for key in y1: ymax = max(ymax, tab_input[key[0]].max())
            ymax += 0.05*np.abs(ymax)
        if (ymin2 is None and len(y2)>0):
            ymin2 = 0
            for key in y2: ymin2 = min(ymin2, tab_input[key[0]].min())
            ymin2 -= 0.05*np.abs(ymin2)
        if (ymax2 is None and len(y2)>0):
            ymax2 = -1e10
            for key in y2: ymax2 = max(ymax2, tab_input[key[0]].max())
            ymax2 += 0.05*np.abs(ymax2)
    
        if symmetric:
            val = max(np.abs(ymin), np.abs(ymax))
            ymin, ymax = -val, val
            if len(y2)>0:
                val = max(np.abs(ymin2), np.abs(ymax2))
                ymin2, ymax2 = -val, val
    
        rc('mathtext', default='regular')
    
        fig = plt.figure()
        #ax = plt.subplot(111)
        ax = plt.subplot2grid((8,1), (1, 0), rowspan=7)
        axloc = ax
        if len(y2)>0:
            ax2 = ax.twinx()
            axloc = ax2
        
        centre = self.centre
    
        list_lns = []
        for key in y1:
            list_lns.extend(ax.plot(tab_input['s'], tab_input[key[0]], 
                                    next(linecycler), label = key[1],
                                    **kw))
        for elem in list_elem:
            values = self[elem]
            if values is not None:
                pos = values['s']
                ax.axvline(pos, linestyle="--", color="k")
        for key in y2:
            list_lns.extend(ax2.plot(tab_input['s'], tab_input[key[0]], 
                                     next(linecycler), label = key[1],
                                     **kw))
        # added these three lines
        labs = [l.get_label() for l in list_lns]
        leg = axloc.legend(list_lns, labs, loc=loc)
        leg.get_frame().set_alpha(0.5)
    
        ax.set_xlabel(xtit)
        ax.set_ylabel(ytit1)
        ax.set_xlim(xmin, xmax)
        ax.set_ylim(ymin, ymax)
        if len(y2)>0:
            ax2.set_ylabel(ytit2)
            ax2.set_ylim(ymin2, ymax2)
        axloc = plt.subplot2grid((8,1), (0, 0), frame_on=False)
        axloc.set_xlim(xmin, xmax)
        axloc.get_yaxis().set_visible(False)
        axloc.get_xaxis().set_visible(False)
        #ax2.set_ylim(0, ymax2)
        if len(y2)>0:
            self.plot_lattice(ax=axloc, ymin=ymin2, ymax=ymax2, centre=centre,
                              **kw)
        else:
            self.plot_lattice(ax=axloc, ymin=ymin, ymax=ymax, centre=centre,
                              **kw)
        if (file_out is None):
            plt.show()
        else:
            plt.savefig(file_out)
        plt.close('all')
        self.set_start(elem0)
        return

            
if __name__ == '__main__':
    # fileinp = Path(r"C:\01_Projets\02_EnCours\Collisionneurs\FCC\hh\ring_generate\fcc_hh_250mm")
    # tfs = TfsFile(fileinp / "fcc_hh_250mm_000_ring.svy", start="IPD")
    rc("figure", dpi=200)
    rc("legend", columnspacing=1.2, handletextpad=0.4, 
       handlelength=2, labelspacing=0.4, borderaxespad=0.4)

    tfs = TfsFile(r"./optics_4IPs/FCCee_heb.tfs")
    tfs.plot(start="MQ.A1.56", end="MQ.A1.58")
    tfs2 = deepcopy(tfs)
    exit
    
    arc, pos, side = np.meshgrid(np.arange(8)+1, ["E", "S"], ["LEFT", "RIGHT"],
                                 indexing="ij", sparse=False)
    arc = arc.flatten()
    pos = pos.flatten()
    side = side.flatten()
    list_elem=[
        "{}.DIS_{}.A{}".format(x, y, z) for x, y, z in zip(pos, side, arc)]
    
#    tfs = TfsFile(r"./madx/FCCee_heb.tfs")
    dir_out = Path(r"C:\01_Projets\02_EnCours\Collisionneurs\FCC\Presentations\2021_06_30_FCCee_booster\Images")
    for fil_in, suf, phase in zip(
            [r"./optics_6060/FCCee_heb_Z_6060_col_v2.tfs",
             r"./optics_6060/FCCee_heb_W_6060_col_v2.tfs",
             r"./optics_9090/FCCee_heb_H_9090_col.tfs",
             r"./optics_9090/FCCee_heb_ttbar_9090_col.tfs"],
            ["W", "Z", "H", "ttbar"],
            ["6060", "6060", "9090", "9090"]
            ):
        tfs = TfsFile(fil_in)
        tfs.plot(start="S.DIS_RIGHT.A2", end="IP3", alpha=1, 
                 list_elem=list_elem, 
                 file_out=dir_out/"optics_{}_{}_ESS3.png".format(
                     phase, suf))
        tfs.plot(start="S.DIS_RIGHT.A6", end="IP7", alpha=1, 
                 list_elem=list_elem, 
                 file_out=dir_out/"optics_{}_{}_ESS7.png".format(
                     phase, suf))
        tfs.plot(start="S.DIS_RIGHT.A5", end="E.DIS_LEFT.A6", alpha=0.8, 
                  list_elem=list_elem, 
                  file_out=dir_out/"optics_{}_LSS2.png".format(
                      phase))
        tfs.plot(start="S.DIS_LEFT.A5", end="E.DIS_LEFT.A5", 
                  list_elem=list_elem, 
                  file_out=dir_out/"optics_{}_dis.png".format(
                      phase))
        tfs.plot(start="MQ.A1.56", end="MQ.A1.58", list_elem=list_elem, 
                  file_out=dir_out/"optics_{}_cell.png".format(
                      phase))
        tfs.plot(list_elem=list_elem, alpha=0.5, 
                  file_out=dir_out/"optics_{}_all.png".format(
                      phase))
