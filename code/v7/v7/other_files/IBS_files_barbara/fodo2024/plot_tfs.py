import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy.constants as scicon
import sys

plt.rcParams.update({'font.size':18})
plt.rc('xtick',labelsize=16)
plt.rc('ytick',labelsize=16)
emity_ref = 1.42e-12;
emitx_ref = 0.71e-9;
#emitz_ref = 3.8e-4;
emitz_ref = 1e-3;
bl_ref = 4.38;
end_ramp = 0.32;
fnameref="ibsscan_fcc_acc_10_10_extra_fodo2024.tfs"
head_opt=pd.read_csv(fnameref, header=6, sep='\s+', nrows=0).columns[1:]
optics_ref=pd.read_csv(fnameref, skiprows=8, sep='\s+', names=head_opt)

print(optics_ref)
"""
fnamerr="ibsscan_fcc_noacc_10_10_extra_dpp015.tfs"
head_opt=pd.read_csv(fnamerr, header=6, sep='\s+', nrows=0).columns[1:]
optics_err=pd.read_csv(fnamerr, skiprows=8, sep='\s+', names=head_opt)
optics_err = optics_err.reset_index(drop=True)
print(optics_err)
"""
# Plot emi xy in mm
fig, ax=plt.subplots()
#plt.plot(optics_err["TT"], optics_err["EXI"], "-r", label=r'$\epsilon_x (t)$ w IBS', linewidth=1.0)
#plt.plot(optics_err["TT"], optics_err["EYI"], "-b", label=r'$\epsilon_y (t)$ w IBS', linewidth=1.0)
plt.plot(optics_ref["TT"], optics_ref["EXI"], ".r", label=r'$\epsilon_x (t)$ w IBS', linewidth=1.0,  markerfacecolor='w')
plt.plot(optics_ref["TT"], optics_ref["EYI"], ".b", label=r'$\epsilon_y (t)$ w IBS', linewidth=1.0,  markerfacecolor='w')
#plt.axhline(emitx_ref, color='red', linestyle="--", label=r'$\epsilon_x$ collider')
#plt.axhline(emity_ref, color='b', linestyle="--", label=r'$\epsilon_y$ collider')
plt.ylabel("$\epsilon$ [m.rad]")
plt.xlabel("t [s]")
plt.xticks()
plt.yticks()
ax.ticklabel_format(style='sci',axis='y', scilimits=(0,0),useMathText = True)
#plt.yscale('log')
plt.tight_layout()
plt.legend()

fig, plt.subplots_adjust(left=.17, right=.97, top=.94, bottom=.13)

# Plot emi z  %
fig1, ax1=plt.subplots()
#plt.plot(optics_err["TT"], optics_err["DPP"], "-b", label=r'$\delta$p/p w IBS', linewidth=1.0)
plt.plot(optics_ref["TT"], optics_ref["DPP"], ".b", label=r'$\delta$p/p w IBS', linewidth=1.0,  markerfacecolor='w')
#plt.axhline(emitz_ref, color='b', linestyle="--", label=r'$\delta$p/p collider no BS')
plt.ylabel("$\delta$p/p ")
plt.xlabel("t [s]")
plt.xticks()
plt.yticks()
ax1.ticklabel_format(style='sci',axis='y', scilimits=(0,0),useMathText = True)
#plt.yscale('log')
plt.tight_layout()
plt.legend()

fig1, plt.subplots_adjust(left=.21, right=.97, top=.94, bottom=.13)
"""
fig2, ax2=plt.subplots()
plt.plot(optics_err["TT"], optics_err["EN"], "-b", linewidth=1.0)
plt.axvline(end_ramp, color='b', linestyle="--", label=r'end of ramp')
plt.ylabel("Energy [GeV]")
plt.xlabel("t [s]")
plt.xticks()
plt.yticks()
plt.yscale('log')
plt.tight_layout()
plt.ylim(19.5,46)
plt.legend()
fig2, plt.subplots_adjust(left=.17, right=.97, top=.94, bottom=.13)

fig3, ax3=plt.subplots()
plt.plot(optics_err["TT"], optics_err["BL_NS"]/1e6*scicon.c, "-b", label=r'w IBS', linewidth=1.0)
plt.plot(optics_ref["TT"], optics_ref["BL_NS"]/1e6*scicon.c, ".b", label=r'w/o IBS', linewidth=1.0)
plt.axhline(bl_ref, color='b', linestyle="--", label=r'bl collider no BS')
plt.ylabel("bl [mm]")
plt.xlabel("t [s]")
plt.xticks()
plt.yticks()
plt.tight_layout()
plt.yscale('log')
#plt.ylim(20,46)
plt.legend()
fig3, plt.subplots_adjust(left=.17, right=.97, top=.94, bottom=.13)
"""

plt.show()
