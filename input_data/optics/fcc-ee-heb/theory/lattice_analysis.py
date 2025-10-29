# -*- coding: utf-8 -*-
"""
Created on Mon Oct 25 13:58:48 2021

@author: Achance
"""

import sympy
from sympy import symbols, Symbol, Matrix, integrate, simplify, limit, pprint,\
    init_printing, eye, solveset, pi, Eq, sin, cos, S, trigsimp, expand, factor
from sympy.solvers.solveset import solvify, nonlinsolve

from sympy.plotting import plot
# Symbol definitions

# L, betx, bety, gamx, gamy, H, rho  = symbols(
#     r"L \beta_x \beta_y \gamma_x \gamma_y H \rho", real=True, positive=True)
# theta, alfx, alfy, Dx, Dpx = symbols(
#     r"\theta \alpha_x \alpha_y D_x D'_x", real=True)

L, betx, bety, gamx, gamy, H, Qx, Qy  = symbols(
    r"L betx bety gamx gamy H Qx Qy", real=True, positive=True)
theta, alfx, alfy, Dx, Dpx, Sx, Cx, rho = symbols(
    r"th alfx alfy Dx D'x sin(Qx/2) cos(Qx/2) rho", real=True)

init_printing(use_unicode=True)

# Matrix definitions
def MatDrift(l):
    return Matrix([
        [1, l, 0, 0, 0, 0], 
        [0, 1, 0, 0, 0, 0], 
        [0, 0, 1, l, 0, 0], 
        [0, 0, 0, 1, 0, 0], 
        [0, 0, 0, 0, 1, 0], 
        [0, 0, 0, 0, 0, 1]
        ])

def MatThin(kl):
    return Matrix([
        [1, 0, 0, 0, 0, 0], 
        [-kl, 1, 0, 0, 0, 0], 
        [0, 0, 1, 0, 0, 0], 
        [0, 0, kl, 1, 0, 0], 
        [0, 0, 0, 0, 1, 0], 
        [0, 0, 0, 0, 0, 1]
        ])

def MatThinDip(L, theta):
    return Matrix([
        [1, L, 0, 0, 0, L*theta/2], 
        [0, 1, 0, 0, 0, theta], 
        [0, 0, 1, L, 0, 0], 
        [0, 0, 0, 1, 0, 0], 
        [theta, L*theta/2, 0, 0, 1, L*theta**2/6], 
        [0, 0, 0, 0, 0, 1]
        ])

def MatThinScaling(kl):
    return Matrix([
        [0, 0, 0, 0, 0, 0], 
        [kl, 0, 0, 0, 0, 0], 
        [0, 0, 0, 0, 0, 0], 
        [0, 0, -kl, 0, 0, 0], 
        [0, 0, 0, 0, 0, 0], 
        [0, 0, 0, 0, 0, 0]
        ])

def MatThinDipScaling(L, theta):
    return Matrix([
        [0, 0, 0, 0, 0, -L*theta/2], 
        [0, 0, 0, 0, 0, -theta], 
        [0, 0, 0, 0, 0, 0], 
        [0, 0, 0, 0, 0, 0], 
        [-theta, -L*theta/2, 0, 0, 0, -2*L*theta**2/6], 
        [0, 0, 0, 0, 0, 0]
        ])

# Calculates the synchrotron integrates in the dipole
mat = MatThinDip(rho*theta, theta)
betx1 = mat[0,0]**2*betx - 2*mat[0,0]*mat[0,1]*alfx + mat[0,1]**2*gamx
alfx1 = -mat[0,0]*mat[1,0]*betx + (mat[0,0]*mat[1,1]+mat[1,0]*mat[0,1])*alfx -\
    mat[0,1]*mat[1,1]*gamx
gamx1 = mat[1,0]**2*betx - 2*mat[1,0]*mat[1,1]*alfx + mat[1,1]**2*gamx
Dx1 = mat[0,0]*Dx + mat[0,1]*Dpx + mat[0,5]
Dpx1 = mat[1,0]*Dx + mat[1,1]*Dpx + mat[1,5]
H = betx1*Dpx1**2 + 2*alfx1*Dx1*Dpx1 + gamx1*Dx1**2

list_sync_int = [
    integrate(Dx1, theta),
    theta/rho,
    sympy.Abs(theta)/rho**2,
    integrate(2*Dx1/rho**2, theta),
    integrate(H, theta)/sympy.Abs(rho)/rho
    ]

list_sync_int = [
    simplify(x.subs(rho, L/theta)) for x in list_sync_int
    ]

list_sync_int = [
    simplify(x-limit(x, theta, 0)) for x in list_sync_int
    ]

# Definition synchrotron Integrates for the different elements
IntDrift = lambda L: Matrix([0, 0, 0, 0, 0])
IntThin = lambda L: Matrix([0, 0, 0, 0, 0])
def IntThinDipole(ldip, phi, para):
    list_para = [
        (L, ldip),
        (theta, phi),
        (betx, para[0]),
        (alfx, para[1]),
        (gamx, para[2]),
        (Dx, para[6]),
        (Dpx, para[7])
        ]
    return Matrix([simplify(x.subs(list_para)) for x in list_sync_int])

def calcMatrix(list_elem, revert=False):
    list_mat = [eye(6)]
    if revert:
        for elem in list_elem[::-1]:
            if elem[0] == 1:
                M = MatThin(elem[1])
            elif elem[0] == 2:
                M = MatThinDip(elem[1], elem[2])
            else:
                M = MatDrift(elem[1])
            list_mat.append(simplify(list_mat[-1]*M))
        list_mat = list_mat[::-1]
    else:
        for elem in list_elem:
            if elem[0] == 1:
                M = MatThin(elem[1])
            elif elem[0] == 2:
                M = MatThinDip(elem[1], elem[2])
            else:
                M = MatDrift(elem[1])
            list_mat.append(simplify(M*list_mat[-1]))
    return list_mat

def calcScalingMatrix(list_elem, list_mat=None):
    if list_mat is None:
        list_mat = calcMatrix(list_elem)
    list_revert_mat = calcMatrix(list_elem, revert=True)
    final_mat = sympy.zeros(6,6)
    for elem, Mleft, Mright in zip(
            list_elem, list_mat[:-1], list_revert_mat[1:]):
        M = None
        if elem[0] == 1:
            M = MatThinScaling(elem[1])
        elif elem[0] == 2:
            M = MatThinDipScaling(elem[1], elem[2])
        if M is not None:
            M = M*Mleft
            M = Mright*M
            final_mat = final_mat + M
    return simplify(final_mat)

def calcOptics(list_elem, opt, list_mat=None):
    if list_mat is None:
        list_mat = calcMatrix(list_elem)
    Twiss = [opt]
    for M in list_mat[1:]:
        Twiss.append(Matrix([
            M[0, 0]**2*opt[0] - 2*M[0, 0]*M[0, 1]*opt[1]+M[0, 1]**2*opt[2],
            -M[0,0]*M[1,0]*opt[0] + (M[0,0]*M[1,1]+M[1,0]*M[0,1])*opt[1] -\
                M[0,1]*M[1,1]*opt[2],
            M[1, 0]**2*opt[0] - 2*M[1, 0]*M[1, 1]*opt[1]+M[1, 1]**2*opt[2],
            M[2, 2]**2*opt[3] - 2*M[2, 2]*M[2, 3]*opt[4]+M[2, 3]**2*opt[5],
            -M[2,2]*M[3,2]*opt[3] + (M[2,2]*M[3,3]+M[3,2]*M[2,3])*opt[4] -\
                M[2,3]*M[3,3]*opt[5],
            M[3, 2]**2*opt[3] - 2*M[3, 2]*M[3, 3]*opt[4]+M[3, 3]**2*opt[5],
            M[0, 0]*opt[6] + M[0, 1]*opt[7] + M[0, 5],
            M[1, 0]*opt[6] + M[1, 1]*opt[7] + M[1, 5]
                ]))
    return Twiss

def calcInt(list_elem, list_optics=None, list_mat=None, para=None):
    tabI = Matrix([0, 0, 0, 0, 0])
    if list_optics is None:
        list_optics = calcOptics(list_elem, para, list_mat=list_mat)
    for elem, opt in zip(list_elem, list_optics):
        if elem[0] == 2:
            tabI = tabI + IntThinDipole(elem[1], elem[2], opt)
    return tabI

class HalfLattice(object):
    def __init__(self, lattice, opt=None, scaling=False):
        self.lattice = lattice
        self.list_mat = None
        self.list_Twiss = None
        self.list_I = None
        self.make_mat()
        self.scaling = scaling
        if scaling: self.make_scaling_mat()
        if opt is not None: self.make_all(opt)
 
    def make_mat(self):
        self.list_mat = calcMatrix(self.lattice)
        self.tot_mat = self.list_mat[-1]

    def make_mat_full(self):
        list_mat = calcMatrix(self.lattice[::-1])
        self.tot_mat_full = simplify(list_mat[-1]*self.tot_mat)

    def make_scaling_mat(self):
        self.scaling_mat = calcScalingMatrix(self.lattice, list_mat=self.list_mat)

    def make_Twiss(self, opt=None):
        if opt is not None:
            self.init_Twiss = simplify(Matrix(opt))
        self.list_Twiss = calcOptics(
            self.lattice, self.init_Twiss, list_mat=self.list_mat)
        self.final_Twiss = simplify(self.list_Twiss[-1])

    def make_I(self, opt=None):
        if self.list_Twiss is None:
            self.make_Twiss(opt)
        self.list_I = simplify(2*calcInt(self.lattice, 
                                         list_optics=self.list_Twiss))     
        
    def make_chrom(self, opt=None):
        if self.list_Twiss is None:
            self.make_Twiss(opt)
        self.chrom = Matrix([0, 0])
        for elem, param in zip(self.lattice, self.list_Twiss[:-1]):
            if elem[0] == 1:
                self.chrom[0] -= elem[1]*param[0]
                self.chrom[1] += elem[1]*param[3]
        self.chrom = simplify(self.chrom/2/pi)

    def print_Twiss(self, **kw):
        if self.list_Twiss is None:
            raise ValueError("Twiss parameters not initialized")
        print("Initial Twiss Functions", **kw)
        for i, param in enumerate(
                [r"beta_x", r"alpha_x", r"gamma_x",
                 r"beta_y", r"alpha_y", r"gamma_y",
                 r"Dx", r"D'x"]):
            pprint(r"     {} = {}".format(param, self.init_Twiss[i]),
                  **kw)
        print("Final Twiss Functions", **kw)
        for i, param in enumerate(
                [r"beta_x", r"alpha_x", r"gamma_x",
                 r"beta_y", r"alpha_y", r"gamma_y",
                 r"Dx", r"D'x"]):
            pprint(r"     {} = {}".format(param, self.final_Twiss[i]),
                  **kw)

    def print_I(self, **kw):
        if self.list_I is None:
            raise ValueError("Synchrotron integrates not initialized")
        print("Synchrotron integrate", **kw)
        for i in range(5):
            pprint(r"     I{} = {}".format(i+1, self.list_I[i]), **kw)

    def print_chrom(self, **kw):
        if self.chrom is None:
            raise ValueError("Chromaticity not initialized")
        print("Natural chromaticity", **kw)
        pprint(r"     chrom_x = {}".format(self.chrom[0]), **kw)
        pprint(r"     chrom_y = {}".format(self.chrom[1]), **kw)

    def print_scaling(self, **kw):
        if self.scaling:
            print("Scaling matrix", **kw)
            pprint(r"     {}".format(self.scaling_mat), **kw)

    def make_all(self, opt=None, **kw):
        self.make_Twiss(opt, **kw)
        self.make_I(**kw)
        self.make_chrom(**kw)
            
    def print_all(self, **kw):
        self.print_Twiss(**kw)
        self.print_I(**kw)
        self.print_chrom(**kw)
        self.print_scaling(*kw)
    

class GenericHalfCell(HalfLattice):
    def __init__(self, L = Symbol("L", real=True, positive=True), scaling=False,
                 **kw):
        self.L = L
        for key, val in kw.items():
            setattr(self, key, val)
        self.param = []
        HalfLattice.__init__(self, self.make_lattice(), scaling=scaling)
        self.solve()
    
    def make_lattice(self):
        return [[0, self.L]]
    
    def solve(self):
        pass

    def print_param(self, **kw):
        if len(self.param)>0:
            print("Interest params", **kw)
            for key, val in self.param:
                print(r"     {} = {}".format(key, val, **kw))
                
    def print_all(self, **kw):
        self.print_param(**kw)
        HalfLattice.print_all(self, **kw)
            
            
class FODOHalfCell(GenericHalfCell):
    def __init__(self, L = Symbol("L", real=True, positive=True),
                 k1 = Symbol("k1", real=True, positive=True),
                 mu = Symbol("mu", real=True, positive=True),
                 theta = Symbol("theta", real=True), **kw
                 ):        
        GenericHalfCell.__init__(self, L=L, k1=k1, mu=mu, theta=theta, **kw)

    def make_lattice(self):
        return [[1, self.k1/2/self.L], [2, self.L/2, self.theta/2], 
                [1, -self.k1/2/self.L]]
        
    def solve(self):
        Sx = Symbol('sin(mu/2)', real=True, positive=True)
        Cx = Symbol('cos(mu/2)', real=True)
        rules = [(Sx, sin(self.mu/2)), (Cx, cos(self.mu/2))]
        self.k1 = simplify(solvify(
            self.tot_mat[0,0]*self.tot_mat[1,1]-1+Sx**2, 
            self.k1, S.Reals)[1])
        self.param = [("k1", simplify(self.k1.subs(rules)))]
        self.lattice = self.make_lattice()
        self.make_mat()
        self.make_mat_full()
        betx = simplify(2*self.tot_mat[0,1]*self.tot_mat[1,1]/2/Sx/Cx)
        bety = simplify(2*self.tot_mat[2,3]*self.tot_mat[3,3]/2/Sx/Cx)
        gamx = simplify(1/betx)
        gamy = simplify(1/bety)
        Dx = simplify(-self.tot_mat[1,5]/self.tot_mat[1,0])
        opt = [betx, 0, gamx, bety, 0, gamy, Dx, 0]
        self.make_all(opt)
        dict_rule = {Cx**2: 1-Sx**2, Cx**4:(1-Sx**2)**2,
                     Cx**6:(1-Sx**2)**3, Cx**8:(1-Sx**2)**4}
        self.final_Twiss = factor(self.final_Twiss, Cx).xreplace(dict_rule)
        self.list_I = factor(self.list_I, Cx).xreplace(dict_rule)
        self.chrom = factor(self.chrom, Cx).xreplace(dict_rule)

        self.init_Twiss = simplify(self.init_Twiss.subs(rules))
        self.final_Twiss = simplify(self.final_Twiss.subs(rules))
        self.list_I = simplify(self.list_I).subs(rules)
        self.chrom = simplify(self.chrom.subs(rules))
        self.k1 = self.k1.subs(rules)
        if self.scaling:
            self.make_scaling_mat()

class AlternativeHalfCell(GenericHalfCell):
    def __init__(self, k1 = Symbol("k1", real=True),
                 k2 = Symbol("k2", real=True),
                 k3 = Symbol("k3", real=True),
                 L = Symbol("L", real=True, positive=True),
                 theta = Symbol("theta", real=True), **kw
                 ):
        GenericHalfCell.__init__(self, L=L, k1=k1, k2=k2, k3=k3, 
                                 theta=theta, **kw)

    def make_lattice(self):
        return [[1, self.k1/self.L], 
                [2, self.L/2, self.theta/2], 
                [1, -2*self.k2/self.L], 
                [2, self.L/2, self.theta/2], 
                [1, self.k3/self.L]]
        
    def solve(self):
        rulek = list(nonlinsolve(
            [2*self.tot_mat[0,0]*self.tot_mat[1,1]-1,
             2*self.tot_mat[2,2]*self.tot_mat[3,3]-1],
            [self.k1,self.k3]))
        for k1, k3 in rulek:
            print("k1 = ", simplify(k1))
            print("k3 = ",simplify(k3))
        rulek = rulek[-1]
        self.k1 = simplify(rulek[0])
        self.k3 = simplify(rulek[1])
        a = sorted(simplify(solveset(self.k1-self.k3, self.k2, S.Reals)))
        a = ["-oo"] + a + ["+oo"]
        simp_cse = sympy.cse([self.k1, self.k3])
        test = [
            (x in simp_cse[1][0].free_symbols) and \
                (x in simp_cse[1][0].free_symbols) for x, _ in simp_cse[0]]
        rule1, rule2 = [], []
        for x, y in zip(test, simp_cse[0]):
            if x:
                rule1.append(y)
            else:
                rule2.append(y)
        rule1 = [(x[0], x[1].subs(rule2)) for x in rule1]
        self.param = rule1
        self.param.extend([("k1", simp_cse[1][0]), ("k3", simp_cse[1][1])])
        self.param.append(("k1 and k3 reals if k2 in ",
                           " U ".join(["[{}, {}]".format(x1, x2) \
                                     for x1, x2 in zip(a[::2],a[1::2])])))
        new_rule = {}
        for x in rule1:
            new_rule[x[1]] = x[0]
        self.lattice = self.make_lattice()
        self.make_mat()
        self.make_mat_full()
        betx = simplify(2*self.tot_mat[0,1]*self.tot_mat[1,1])
        bety = simplify(2*self.tot_mat[2,3]*self.tot_mat[3,3])
        gamx = simplify(1/betx)
        gamy = simplify(1/bety)
        Dx = simplify(-self.tot_mat[1,5]/self.tot_mat[1,0])
        opt = [betx, 0, gamx, bety, 0, gamy, Dx, 0]
        self.make_all(opt)
        self.init_Twiss = simplify(self.init_Twiss.xreplace(new_rule))
        self.final_Twiss = simplify(self.final_Twiss.xreplace(new_rule))
        self.list_I = simplify(self.list_I.xreplace(new_rule))
        self.chrom = simplify(self.chrom.xreplace(new_rule))

class SuperBendHalfCell(FODOHalfCell):
    def __init__(self, L = Symbol("L", real=True, positive=True),
                 k1 = Symbol("k1", real=True, positive=True),
                 mu = Symbol("mu", real=True, positive=True),
                 theta = Symbol("theta", real=True, positive=True),
                 a = Symbol("a", real=True, positive=True),
                 b = Symbol("b", real=True), **kw
                 ):        
        GenericHalfCell.__init__(self, L=L, k1=k1, mu=mu, theta=theta,
                                 a=a, b=b, **kw)
        # self.fodo = FODOHalfCell(L=L, k1=k1, theta=theta, mu=mu)
        # self.list_I = simplify(self.list_I-self.fodo.list_I)

    def make_lattice(self):
        return [[1, self.k1/2/self.L], 
                [2, (1-self.a)*self.L/4, (1-self.a*self.b)*self.theta/4], 
                [2, self.a*self.L/2, self.a*self.b*self.theta/2], 
                [2, (1-self.a)*self.L/4, (1-self.a*self.b)*self.theta/4], 
                [1, -self.k1/2/self.L]]        
   
    def solve(self):
        FODOHalfCell.solve(self)
        Sx = Symbol('sin(mu/2)', real=True, positive=True)
        list_I = []
        ab = Symbol('|b|', real=True, positive=True)
        abm1 = Symbol('|a b-1|', real=True, positive=True)
        absrule = {sympy.Abs(self.b): ab, sympy.Abs(self.a*self.b-1): abm1}
        rules = [{Sx: sin(self.mu/2), ab: sympy.Abs(self.b), 
                  abm1: sympy.Abs(self.a*self.b-1)}]
        list_I = []
        for II in self.list_I:
            II = II.xreplace({sympy.sin(self.mu/2): Sx})
            II = simplify(II).xreplace(absrule)
            num, den = sympy.fraction(II)
            den = factor(den)
            num = sympy.expand(num)
            func_num = lambda x: sympy.collect(x, Sx, func=lambda y: factor(y, self.a))
            II = sympy.collect(
                num, [ab, abm1], 
                func=lambda x: simplify(sympy.collect(x, Sx, func=func_num)))
            II = simplify(II/den)
            list_I.append(II.xreplace(rules))
        self.list_I = list_I


class TMEHalfCell(GenericHalfCell):
    def __init__(self, k1 = Symbol("k1", real=True),
                 k2 = Symbol("k2", real=True),
                 s1 = Symbol("s1", real=True, positive=True),
                 s2 = Symbol("s2", real=True, positive=True),
                 s3 = Symbol("s3", real=True, positive=True),
                 Ld = Symbol("Ld", real=True, positive=True),
                 L = Symbol("L", real=True, positive=True),
                 mux = Symbol("mux", real=True, positive=True),
                 muy = Symbol("muy", real=True, positive=True),
                 theta = Symbol("theta", real=True),
                 **kw
                 ):
        GenericHalfCell.__init__(self, L=L, k1=k1, k2=k2, s1=s1, s2=s2, s3=s3, 
                                 Ld=Ld, theta=theta, mux=mux, muy=muy, 
                                 **kw)

    def make_lattice(self):
        return [[2, self.Ld/2, self.theta/2], 
                [0, self.s1], 
                [1, self.k1], 
                [0, self.s2], 
                [1, -self.k2], 
                [0, self.s3]]
    
    def solve(self):
        M = self.tot_mat
        betx = simplify(sympy.sqrt(-M[0,1]*M[1,1]/(M[0,0]*M[1,0])))
        bety = simplify(sympy.sqrt(-M[2,3]*M[3,3]/(M[2,2]*M[3,2])))
        betx = Symbol("betx", real=True, positive=True)
        bety = Symbol("bety", real=True, positive=True)
        gamx = simplify(1/betx)
        gamy = simplify(1/bety)
        Dx = simplify(-self.tot_mat[1,5]/self.tot_mat[1,0])
        Dx = Symbol("Dx", real=True)
        rho = Symbol("rho", real=True)
        opt = [betx, 0, gamx, 
               bety, 0, gamy, 
               Dx, 0]
        self.make_Twiss(opt)
        self.make_I()
        rulek1 = simplify(list(solveset(self.final_Twiss[-1], self.k1))[0])
        print(rulek1)
        rulek2 = simplify(list(solveset(self.final_Twiss[1].subs(self.k1, rulek1), 
                          self.k2, S.Complexes))[0])
        print(rulek2)
        self.k1 = simplify(rulek1.subs(self.k2, rulek2))
        self.k2 = rulek2
        # self.lattice = self.make_lattice()
        # self.make_mat()
        # opt = [betx, 0, gamx, bety, 0, gamy, Dx, 0]
        # self.make_Twiss(opt)
        

class TMEHalfCell2(GenericHalfCell):
    def __init__(self, k1 = Symbol("k1", real=True),
                 k2 = Symbol("k2", real=True),
                 a = Symbol("a", real=True, positive=True),
                 b = Symbol("b", real=True, positive=True),
                 L = Symbol("L", real=True, positive=True),
                 mu = Symbol("mu", real=True, positive=True),
                 theta = Symbol("theta", real=True),
                 **kw
                 ):
        GenericHalfCell.__init__(self, L=L, k1=k1, k2=k2, a=a, b=b, 
                                 theta=theta, mu=mu, 
                                 **kw)

    def make_lattice(self):
        return [[2, self.a*self.b*self.L/2, self.theta/2], 
                [0, self.a*(1-self.b)*self.L/2], 
                [1, -self.k1/self.L], 
                [0, self.L*(1-self.a)/2], 
                [1, 2*(1+self.k2)*self.k1/self.L], 
                # [0, self.s3], 
                # [1, -(1+self.k2)*self.k1], 
                [0, self.L*(1-self.a)/2], 
                [1, -self.k1/self.L], 
                [0, self.a*(1-self.b)*self.L/2], 
                [2, self.a*self.b*self.L/2, self.theta/2]
                ]
    
    def solve(self):
        M = self.tot_mat
        Cx = cos(self.mu)
        Sx = sin(self.mu)
        Sx2 = Symbol("sin(mu/2)", real=True, positive=True)
        k2x = simplify(list(sympy.solveset(self.tot_mat[0,0]-1+2*Sx2**2, self.k2))[0])
        k2y = list(simplify(sympy.solveset(self.tot_mat[2,2]-1+2*Sx2**2, self.k2)))[0]
        diffk2 = sympy.fraction(simplify(k2x-k2y))[0]
        rulek1 = simplify(list(solveset(diffk2, self.k1))[-1])
        betx = simplify(-Sx/self.tot_mat[1,0])
        bety = simplify(-Sx/self.tot_mat[3,2])
        gamx = simplify(1/betx)
        gamy = simplify(1/bety)
        Dx = simplify(-self.tot_mat[1,5]/self.tot_mat[1,0])
        self.param = [
            ("k1", rulek1),
            ("k2", k2x),
            ("betx", betx),
            ("bety", bety),
            ("alfx", 0),
            ("alfy", 0),
            ("Dx", Dx),
            ("D'x", 0),
            ]       
        betx, bety  = symbols(r"betx bety", real=True, positive=True)
        Dx  = symbols(r"Dx", real=True)
        opt = [betx, 0, 1/betx, bety, 0, 1/bety, Dx, 0]
        self.init_Twiss = opt
        self.final_Twiss = opt
        self.list_Twiss = [opt]
        self.list_I = simplify(
            2*calcInt([[2, self.a*self.b*self.L/2, self.theta/2]], para=opt))
        # self.make_all(opt)

        # self.k2 = simplify(k2x.subs(self.k1, rulek1))
        # self.k1 = rulek1
        # self.lattice = self.make_lattice()
        # self.make_mat()
        
        # betx = simplify(sympy.sqrt(-M[0,1]*M[1,1]/(M[0,0]*M[1,0])))
        # bety = simplify(sympy.sqrt(-M[2,3]*M[3,3]/(M[2,2]*M[3,2])))
        # betx = Symbol("betx", real=True, positive=True)
        # bety = Symbol("bety", real=True, positive=True)
        # gamx = simplify(1/betx)
        # gamy = simplify(1/bety)
        # Dx = simplify(-self.tot_mat[1,5]/self.tot_mat[1,0])
        # Dx = Symbol("Dx", real=True)
        # rho = Symbol("rho", real=True)
        # opt = [betx, 0, gamx, 
        #        bety, 0, gamy, 
        #        Dx, 0]
        # self.make_Twiss(opt)
        # self.make_I()
        # rulek1 = simplify(list(solveset(self.final_Twiss[-1], self.k1))[0])
        # print(rulek1)
        # rulek2 = simplify(list(solveset(self.final_Twiss[1].subs(self.k1, rulek1), 
        #                   self.k2, S.Complexes))[0])
        # print(rulek2)
        # self.k1 = simplify(rulek1.subs(self.k2, rulek2))
        # self.k2 = rulek2
        # self.lattice = self.make_lattice()
        # self.make_mat()
        # opt = [betx, 0, gamx, bety, 0, gamy, Dx, 0]
        # self.make_Twiss(opt)

if __name__ == '__main__':
    # print("**************************************************")
    # print("   FODO cell")
    # print("**************************************************")
    # FODO = FODOHalfCell(scaling=True)
    # FODO.print_all()
    # print("**************************************************")
    # print()

    # print("**************************************************")
    # print("   Alternative cell")
    # print("**************************************************")
    # alt_cell = AlternativeHalfCell()
    # alt_cell.print_all()
    # print("**************************************************")
    # print()

    print("**************************************************")
    print("   Super Bend cell")
    print("**************************************************")
    alt_cell = SuperBendHalfCell()
    alt_cell.print_all()
    print("**************************************************")
    print()

    # print("**************************************************")
    # print("   TME cell")
    # print("**************************************************")
    # alt_cell = TMEHalfCell2()
    # alt_cell.print_all()
    # print("**************************************************")
    # print()

