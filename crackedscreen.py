#!/usr/bin/env python3
"""ThreeJSCrackedScreen in a truecolour terminal."""
import argparse, base64, json, math, os, re, select, signal, sys, time, zlib
try:
    import termios, tty
except ImportError:
    termios=tty=None

# PAGE: pure logic ported from ThreeJSCrackedScreen/index.html lines 160-255.
# crackImpact constants and draw order are from index.html lines 169-244.
def poly_area(poly):
    a = 0
    for i in range(len(poly)):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % len(poly)]
        a += x1 * y2 - x2 * y1
    return a / 2

def crack_impact(px, py, size, spread, rand):
    spokes = 9 + math.floor(rand() * 7)
    K = 4 + math.floor(rand() * 3)
    ring_r = size * (0.07 + rand() * 0.08) * spread
    base = rand() * math.pi * 2
    angles = []
    for i in range(spokes): angles.append(base + ((i + (rand() - 0.5) * 0.6) / spokes) * math.pi * 2)
    seg = size * 0.025
    def jag(a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]; ln = math.hypot(dx, dy)
        n = min(8, math.floor(ln / seg)); out = [a]
        for s in range(1, n):
            t, off = s / n, (rand() - 0.5) * (ln / n) * 0.5
            out.append([a[0] + dx * t - (dy / ln) * off, a[1] + dy * t + (dx / ln) * off])
        out.append(b); return out
    pt = []
    for a in angles:
        row = [[px, py]]
        for k in range(1, K + 1):
            r = ring_r * math.pow(k / K, 1.5) * (1 if k == K else 1 + (rand() - 0.5) * 0.15)
            row.append([px + math.cos(a) * r, py + math.sin(a) * r])
        pt.append(row)
    spoke_edge, ring_edge, ring_kept = [], [], []
    for i in range(spokes):
        j = (i + 1) % spokes; spoke_edge.append([]); ring_edge.append([None]); ring_kept.append([False])
        for k in range(K): spoke_edge[i].append(jag(pt[i][k], pt[i][k + 1]))
        for k in range(1, K + 1):
            ring_edge[i].append(jag(pt[i][k], pt[j][k])); ring_kept[i].append(k == 1 or k == K or rand() < 0.6)
    def follow(poly, line):
        for s in range(1, len(line)): poly.append(line[s])
    def rev(line): return line.copy()[::-1]
    cells, lines = [], []
    for i in range(spokes):
        j = (i + 1) % spokes; k0 = 0
        for k1 in range(1, K + 1):
            if not ring_kept[i][k1]: continue
            poly = [pt[i][k0]]
            for k in range(k0, k1): follow(poly, spoke_edge[i][k])
            follow(poly, ring_edge[i][k1])
            for k in range(k1 - 1, k0 - 1, -1): follow(poly, rev(spoke_edge[j][k]))
            if k0 > 0: follow(poly, rev(ring_edge[i][k0]))
            poly.pop()
            tilt = (1 - k1 / K) * (0.5 + rand() * 0.5); direction = rand() * math.pi * 2
            cells.append({'poly': poly, 'off': [math.cos(direction) * tilt, math.sin(direction) * tilt]}); k0 = k1
        for k in range(K): lines.append({'pts': spoke_edge[i][k], 'w': 1.6, 'bright': 0.8 + rand() * 0.2})
        for k in range(1, K):
            if ring_kept[i][k]: lines.append({'pts': ring_edge[i][k], 'w': 1.2, 'bright': 0.45 + rand() * 0.4})
        if rand() < 0.5: lines.append({'pts': ring_edge[i][K], 'w': 1.1, 'bright': 0.35 + rand() * 0.3})
        a, p = angles[i], pt[i][K]; length = size * (0.15 + rand() * 0.75) * spread; run = [p]
        branch_at = 2 + math.floor(rand() * 4) if rand() < 0.5 else -1
        for s in range(8):
            a += (rand() - 0.5) * 0.35
            p = [p[0] + math.cos(a) * (length / 8), p[1] + math.sin(a) * (length / 8)]; run.append(p)
            if s == branch_at:
                ba = a + (-1 if rand() < 0.5 else 1) * (0.3 + rand() * 0.4); bl = length * (0.15 + rand() * 0.3)
                lines.append({'pts': jag(p, [p[0] + math.cos(ba) * bl, p[1] + math.sin(ba) * bl]), 'w': 0.9, 'bright': 0.5 + rand() * 0.3})
        lines.append({'pts': run, 'w': 1.2, 'bright': 0.65 + rand() * 0.3})
    outline = [pt[0][K]]
    for i in range(spokes): follow(outline, ring_edge[i][K])
    outline.pop()
    return {'cells': cells, 'lines': lines, 'outline': outline, 'ringR': ring_r}

def classify_gesture(dx, dy, ms):
    if math.hypot(dx, dy) < 10 and ms < 400: return 'tap'
    if abs(dx) > 40 and abs(dx) > abs(dy) * 1.5: return 'next' if dx < 0 else 'prev'
    return 'none'
# END PAGE

CSI_RE = re.compile(r'\x1b\[[0-?]*[ -/]*[@-~]')
SS3_RE = re.compile(r'\x1bO[@-~]')
ESC_PREFIX_RE = re.compile(r'\x1b(?:\[[0-?]*[ -/]*|O[ -/]*)$')
MOUSE_RE = re.compile(r'\x1b\[<([0-9]+);([0-9]+);([0-9]+)([Mm])')
RAMP = ' .,:-~=+*vxo%#&W@'
ESC_WAIT = 0.25
PAGE_W, PAGE_H = 860, 1864

ROOM_SIZE = (128, 96)  # Kiara Interior HDR, crop, page exposure 4
ROOM_DATA = (
    b"c-oA*XHc8jwyyjC{<wAaS{<C)b~{IGayFQ3a?V)@BoH8hNJ3a3K;)c7l0YCbh@3IOfH6541IA<&0Fj-0-yz{%XYF(A)ZVVQW=+jc"
    b"qN|@V#yiFoSQ@HhkakE1b4P0vdrLzrV;u`4ZBqjcD`Rb;URW8uur$`PG<snH8^Nk&VWeqcsA;CJZl<qls;6qIt74-2+(<{+SX<fJ"
    b"P|ZU3nYFQ+t%<smg_eVv7Rp}V*-FR7S`Y1D>}GF>b~I*HGa743QFf-@E;c@BhqC<mT1Hw!S!PRBE~}DOQIf}`XEO^kDvGk}D+(Ga"
    b"3+q8u^wx&*x$)PtV*@Fv>6sb%KmPjf{}ohqeERb3-%s-D`r(8Bt%U!6{Pp9@Uq5~bcYkG6_T@5IMke<5w$8Q|mIPn#SaL{8Y*ge+"
    b"Vp3XOaaBivUvO?w-E$>n9L6&U@0Xa#3=SrzWS2%n#nH=~3YiVL#Wgv!%CxMa#8fIJI*~{W#pAFZF81aI>h4Gz7ke`YD?>XA1AuI9"
    b"plPb7ZYiW~X$0i8EDV9UmbsyDBb2#;hN+&KsjjNAu8OhFb0ckKBW)$a7tbsWpIhoavouhJ5I9<B0)I5{x70>h>!KWtP(uDqtn#+T"
    b"Dh~&9tgEdb#;Kw(sjf7=u{^uACa=D_sEV0i&Y+gjvnm-mja9V9DtZH`n$g}|{cd^`lmz^<i~mRbt2;k^{V)7;YW^GkfBo3|@s0o2"
    b"k57O7_$*vM{rGnL<NHx+0=1~B6XAk&M|nHg*vF7b(V@Yqak0^4QgUh@Ji`0>=QA1%^i8lHnBah*w7e=Jk(^an9T}ZiRMAQ+YszQT"
    b"QE64F*+TxY$;6N_;P39@V5YC;;bM!hGqtxcv@z2I_>kDfI%)#QhMEEy{9Mfh8x0_D2GUnI(N#4Pk~e&zWT^GbKog{Bq5s@MSJ6yQ"
    b"#nMpC-b~BhOw-NIz|m6M*-95>Z|n;E9gJHWYC2o$FisXYH@g5&mnwQnJu|DZg4$MF&{)f;E-S2L<dzrbRF&j5*Az9^6gO2DH`bPP"
    b"w$?4qO)bn$rln`)=9T^r`2S~qP1onI-~at6zT)5bLvH{0E+G8<L<srx>!-uNzVrY3e(={{!o%;Ue|_iu^?mQhS6+H}^yKS456>W9"
    b"AA+-^OHxc!1TiopDIty$nUq#gT-}Ms`4=*q?H$lK56|F$fQ<Z_;NZ~Q;s#1gGNY=!sG=pG!2<qiImL;oxlz%{Aw)7Bhw}j6(N{+!"
    b"Y@BS2?aU3VOms{I@Kp`9RZR6Ygi`<C(mR)$iJqFVj*5W1ma>7Cl7Xg@o~ELnhJvoTyqTVo`3nUT9VIJ6ReMu)dsE=A?`SUI5AZ=K"
    b"2jjM;+MbRkFK0_%v_p^=vZff!C%dVV+QBMpsw=6jpjVaVS2CzI%)Hh*Mr&P3OC6)RuC%AUe(Bxp;{04@HkC#z|Negl;6MNW%B$)A"
    b"Klq0h_x${v5c~J9M*{NS_&>fK{P@m)_ii0h{l_<m!pUDhjs^Pb^sgUBe|<kB6Jih9i*}Bl&Mw~8mJZ=BLqhz0Gg4BL<Kj}%3QB6a"
    b"@wkA3(ndG;0B;X>VnARPofQ%iK`U>KiBB!A2L7!DB|`p?|0&d{m}DX`43EXSBO(7)QO?$mmV)HBFxEEFQ#aIB)z^A1BQ7Z`{zO?;"
    b"Tvbt8<GGxUnxejz3Z%M`HjsaA_(EA<>zug&ySAFVwyGS+_=Tdi4!q}?xxNat06P;+H(LWCe?2#QBk+Heqe*)+tGBDg+r`@7!;ye>"
    b"t!04uP+O|<y6WjItkSy5qMEY8>e9U0vi!FClD2wgE2|XDzo(;ddEwpi`vq!V9)nr;e`Egd%Buc9`3I)d0dN7{@25Y$9ew|L0IR@o"
    b"Am@MZ*A_qiI4A$tXD9)oP6a35PXhd+zJJ+uat+irbhNZ`^l)=0_+YcrGEx(g5>s+Z>w0{B1M(ORctR`|_y-2$mNXMX!iy?9qT^DF"
    b"tJ;by+X_n?sB|HJ@Sm7us1AYu3-Vvh)xpxvTpv2GnV}{)kD>N+eJ!OIFLdj3aI8%CvIJD3j}_TfQ{?WgKd)TBeBsK4-!A|5&x;p-"
    b"yL9QF7k>Na?-zc#aO?W@$9L~YiadNSFJ`PEXP^ls@Z8!+&DvPQ)lT2RT-(V~7ikCiZ-jC%X=|+Q?`g*&Z38?JL?2XLNoG?8wY4U{"
    b"r?I%TzKm5>Tw6}7VHU8;3p*N^9Svpepr(r6uIAO{rIn?n{6czJMg9MTe@aEymw)H~<2#Z>`|(}i>cS8l3*jGr|FSR0|8Lx{pSB^@"
    b"e|+2d-~0tF03vnh>l5|uGdCix0D<yzLwZ?T+TuLib24)>l2gHdO6y+v3jHUPl7+=!fPZ0G8}wgBO&9P7|Dl&R=a;Yq{WrV#@BRz<"
    b"k8?-bga0EPtZdEnEsb=*d2}@tAempN%BiTT8yT9}SUcESJKEYfSz9@nnpmr=YfDK=KY1*2|IXbT*Z#bI>B`05E?@lh((nKL?U#T2"
    b"`s;uE_S^sZ{U87Fo3fm^uA02L-g65BHCG#bJ2NdOOC6-`x&HwFy4Ss(ekgl_H}WOk9n8O_I={V^*4x7DXs&`*TUn9^`49ZNn##MH"
    b"Dmp>Ul>@!)YadtFR@WG%rRCMl{}cWcM%(%P^W*#3Uq8OVYU7>!*N-!yPKE2Sun-Quf87<ffRl6J0{slZm-8+hPmcNanVrvQv~}?E"
    b"!UpQ;nqtu?Y8Ev+Gbc5xh*90`i}lT+)kenW!~7ExNGPuA3?_s^T|~#H3H`sdklC06{WpuAkenSEl_1D}tQYXNG}J^n*$A7juE7g6"
    b"RYgfPMM(`MY1QW%y1J(3=5`hq_7;{7=4SQ=hL-B;x{?yoPacWfyM6E0wVPKjLM>dm{M)79f4%VgKQ8|Mj|;#3a`Bg6uP921X+4)S"
    b")ls&9;<7ccGkf7^p^LCFgcgi)Fopad?CbVNI|gIjLj5pc{;kyo9d-2n_KL2Sn)asJj@FL0=9Vf(Zg+EKPfK-ob5&Ps_3OUQjkWdl"
    b"^$p-(Qdaj}Fd6=*fbF+0|F;%EptAVe(?7mJdj$^%KR-1@#|ygZ&%{1E?*iXGbH07ye>vlPIpYe+e-XYx7#(;is0f~~Z}jKmwf7@!"
    b"_&|z-qlcxXeF7ztnv+M(DM-sIW>k0ic>BPBnwV9F^TZN^fPWX{KdjO58AX+C^zxR1lKPy&%G6AHd{S0qWC9^5#K+sq-NoL@NDHP="
    b"XKPb?bA1CHjpy=`O0uGg(obLL8LMgN8yH)en%Wqf+8G<$>gk)Ss_96GOFe!la_82)8`p1KyL9=|FPE?Udhy~f7k>N4g-ibsY%cx&"
    b"hqTxe4JBEl7fR-OD!|{?^o652@HY_pj~UEAL;XDg9!^A@TbRE`V|h+nZDA*?=ygX`Pdlr#nbpzS4*aW2^Ix^r^nhBbd)jIT`+GJw"
    b"wm{4>CZnVZrkC$uKY#!F3H0OJ=X3qnDEx(@<elx$L1KUZDzF-$ZSEfRGrfiUzYCi0;kPfl-#+i3oot+)Yzge>D-UAy1F(OGy5I|S"
    b"<m5s5a<cR7(_U&81LNuEj`GS(NuuWD=jPJVvP&4XJ-*&PIrO@;yjq;67cnT9QPU&zpB@2!!Ti~r$EeH7uSm`)j7`iUhsP2EL$ID0"
    b"G{PQkSY9Y+7kf)5YZF6VEhRZ|MQKq5Dd2CQrE3EG^$aX^^(}RD&0lDnC@X7;1ONLXcW&N={J(bb%9Y<P3iAJ#-y!*b|K~q{{|^Ys"
    b"ACjVv)t^bjL~5%09BHd>XCladXKQ^|J3}`I6W~8Q&>M(xe(8fE2YNPF=0fs!H!_C0YI{2x;A+s;P}Npn(NfFoZLjNXt9u3NV7(da"
    b"-`d*Q+}tT;mgdozTU(sNqth>EXJ;p;-#(vx`vQUZ{N>Z<pN8|}JEXmlcg))SAixK_r$^i0zwq^3DMFJGCi#!kvtu?q`u64E%h~?t"
    b"Gv23D_UZBV+0oYLQ_%Le&-@=>p+`f5;M-%O&ki;rlnt!5pnwoRAO8SfpWK}M!ore_oD!Hn{c!l);`%IlJ@9`SOe|&f5(r_C|CHEt"
    b"dPNKH&n>FW%qvSuFNlsyCzE3W1A}p%7?iV}wTTW6gN8sLAr$&L&t${_zMSM^a~pFb6LS-D8&h)|6H^;qeRDMp10`imF)_&p_aEQB"
    b"dFR&kJHY?)ua~bv2!8$j;xC|!7k|BQ_0koory^>K(gqreraI3B{tx+Yq2p|&53?xJ)~K0P-O=1k@I;V&(Gh{(EmirQtm2+#=9?bY"
    b"KzB3nZ)H`q)Rnce%KJK4px$;?Z(Hr~>ptKQ*h@=GbMlJTH#xie$GiMv?*7T%!6}G;cq*)g<L_UNzI{G`wY0i<e`EUlm*cNzdtXoY"
    b"PxxCZPNXlVd!J9aU(R@6KJ9+}eDL)%4?gns6aR?6`RRmve6afE6X)xvU10wG3*<jk!P(bOd+xrJPY^)}$L9kx3xt`2kE)t>F13J8"
    b"X99nibAW$AX;V&dqmQRoNbt*2R$ow1XmK_0PZO9=X(N?hn@%lBOwEgmO(lg!1^5ShV}QTCjj6sL&dU>xbVE3p8tE&_h{;Jlk(GF?"
    b"V_>ACXJTw-4JDwhXQ8ES`a;K4>xI6UsN{otk8b~Y`}XzQe_Xoq`)`-7{&MlkKQCPT$A!!Pyma}OOII#ml@JwCRg}`xP&Cng?qZ`4"
    b"{sZ%mv!#xUmA;XVYGZ9>cSmQimrE$#J(7THtuE}UXY{sIjPy1R^|p63*S0lOw$_(J3G{b1^mo?xLloLsBZK|h+w84vPH9PLW@h2m"
    b"7I%+-ynpah-@X8LaPp(CpFoG-K0(qRmsdBjm&d-I@j+ier+ey7#81b&K>N$5Jy<`V?tVJqd_LoTI$=Zde?Hs)`e`51{@a(sFP~u|"
    b"I{EtL=+mczFP{!v{i4newjd(#A4*B12Ko8pFkb1&X+=flY1C3$g@8YmUYA$eip6+^hJ=>Z_XQKl#ns)wpC%Z78mP4Dv>Zl!N-iZj"
    b"<z*<v-#^&P1LNjwXJcj%;OB?MczB>(%}q@N{3S$W#2#zwnP_Pn>*$$l>zQlmm}zL5s%jW1Jkxw4B6j!ogIj;zx%21kD;EUL1O5*q"
    b"C~SWF=Y?PYdGYe4YZ6Z%tH?|0sVN$3D<f?Tl;q{a#l$PBn+l5SFxbEn2BWi~th>9fjGj*k#<kVbx*JRT+A81nH4XQ7b+)kD8>`zI"
    b"D%u;$2f7+Sf+%#b-VVLq-r;QTaLbux(Xr{got?Ae<1c4G{^ab4^Z8`&)A9c2)59-kM_*3)-#&xq99PyhmsPaF%hN;d=M%6Xj-iwP"
    b"=`ru~r-M%?`w)@OX9s7e`^U#zAP<LMKOYLne>(X5>F^95ogJK>@{f<<4SZxkG?%^l>FnV6h!++b9_;6j_x8+4%_wG6r00~<E86|A"
    b"KAHJdw2DqF#xtBuDXs4p^k3i~lS(UZ$uFtTE`;Hq5uZ$rj7}lGjKt%EJl#E9o$Tx^jDmv*c$|+H#?#8eLP16xu3b`MkJVoo$t!6q"
    b"C~3(lYRbr~O35mVODaBjB6<Iw$juuteBQeC=j}`XymaAL;Q#xjUoTwvMQ|PX9ctmybt$nYG7?W<h=r@MgPFFPlDv(vx|NZJovAi-"
    b"`TE+*uCAUCtZSIRXB5$=y|$>QxxBx<cC^1`<aJMXE32cqx}&kOqp{+3cOz(^3)BGocXqhjJG@dx3H&dd@Oht34nb$fho{Gf$A<@}"
    b"M?m%9(<xt|vx84(d{#qSOC9U<aQEbZcXqP>>1^N9E$9@C=w$CiNcG@opMSW2cFI3H6MW?C6vT%|rzd+y$NNV|dxuB6hevw{hr8&Y"
    b"sIBeI;}ibI)_PDt5Q#ttB?P7=#xocd8PqZwvn9aSFTbRbQS-{%149Z4D{B}a1e57ios_uL0%l_#qdu#kA|;CvlaNJ*;fFx>@$tu?"
    b"&@PVF4%X%*5*gZoFFw%5#$HiI63|JBJ-T}N#+|#59zGU(^yuls2Tvc|e{%cI<6AfH-@JbJ#?>1){<w7u{O7{u3t;}gU%c`=IRE8~"
    b"zg&X5z~zfq#hyHdI?_^+h1;=-j;ggW_>aDmm7$xx$ukA{nu^k9R!MnLAvwS^It1UrD(-Em9O$Tf+t)byroXqNv8$!Fv#F}HsdBKV"
    b"d9bJHb$8Q1cjMUGH*C)C)()?#swOLkzPYx3z~_UGj*j{J{Ef}ct*uS|5qtj-w6(|I**n;2YwZ{r>EGjRL6QUflVgq}27hqC-rHyI"
    b"@3Rm1oc(>y;UVwnh<kjrdvvr5oDU9pd_E7D^AEWDe6TnUoWKSb67}KZ5^s-P*VOHY^NtA*i;E;D$3`=mRT+8Z)FM`pUqAt~1#I6F"
    b"?Lj8Tma+u-Us%=}8Izg^lPA3<jmk{Qpo1NShQ$N~gy67vcUPpdou!klRakfwffxo+wRdoSCMN~_C4v8yKmWXO_xA1kcW&Ohee>R("
    b"8~1MhdF#g2o7b+~xOVx*pMTuE`{!+FzJFY}^v8uOmoHp`u@mma7k|HU@#0nSCyx}Q#59#<bW|0Lv{kH)wHz(=k#<ICM>9Q5%}QoT"
    b"RW%ESpYQ<h=n&sdF#p!7fzG;-zUJ|_Lw#M%U9B*MR>7TX@Ky8BtCrV2&9A$gN8bzs{~gY5Wo2~^mA<vH&fDdle)>8#yGp``=o`D1"
    b"R&?+WIs1T@zs1{I<?XHE38cQ^S3vLdWEbEc9d08r`2GE@!$a=w?$+M^4wt)qa>zYA<UmmN`GUA`xm&yY94-%@vUm4(*t|^+PjC_t"
    b"7WZyxesgD?)zTf{<CPK@ot2W56dPSuQI}Itl~qth3<xYNYbmMg^+2H_qmmi5eURk2jK+xQl$>H#mcaZ=<5LU5qf&?@F#ixw4{ujz"
    b"Cnp<oM?0Iy=mZiuIwUj-;p(oWAS)v&DlH*;@%L+gT)A=mj~f8|>J<Qf<B!YNE?>U($0g7oH!lBq=jQEemoHtt{Kr*@z=g|~!1ym*"
    b"x_IHrr3=9SvAm?Hx{}NbRe6IK&n*o!A^#!y-JQ%loGnU=3R_w_NIvcnfnG5$@tyTx{?)HLS>r>U6QghXy4$+jfPZyYb2Y#}7Zk$S"
    b"2;~3X4ri~vp)oJ7cxq&nQPJBwI9XoaGQardWoROk*>rHUv&Y}w=WlVit32MirJd8OH*MVgEvO4f@&o=h%FCC_-Q@GxySqF4{2d-d"
    b"VQ+hPcXMxV1H|EM?Ch+<;Wm4HYiEtSyS>fX++uI9Z?E}<L{834?r?TkjU9nLUP&>L2{F+ru~8M3_363HluX7;0)bx9$*k{pM<U{q"
    b"a*Jzv0|}wj;`*?N#B6$PCQSaB#c|2GVG#)gBH0HQ=#D}m9Bl2aOo4xNTuMZAVt8~S2J5e-simZ-peQH%+dr<}y7^e-iS#28$;VG+"
    b"A3c$N@JQ<V^}83Z+_-Y(`sJ&C-nx1F`nBtS{PE}2E7$+HeD&g`YnLuv{q^GY3m310|Hw&-swqjoP?6WyR5H_7ce2n&*_(PenPHsG"
    b"ONwY?qhpZ#5kcOuB)_gkW?x&)>#q8Vq0Y&%k^Y|cp0;|p2zRwq5BIhX_qGl7whq2(c{@DF=I()-o7-~p=sP<f`3IcQ$;GPD+O>@Z"
    b"dVXa&vw4rd0ci~9yL;PvdmKk6ME6i5Z+~<5U~^9x6nAf5o{%bccZ<#4Vso~5ylpO26>o>bg_XUwu>wzF&VrZQT=vSwI-AE{-&w^4"
    b"lV=x}xVw9W`FR9C?~H^PYEEuSEJeUSrzAclpA;NiSl-5{>qR*`C#Dw{SHB7fBvFeS$dts4{K~Z4vV^q4sD$j0uvou;CBLnuorQ^`"
    b"y<J>F8YMP4DlQG@M>NnkQdiSZex~%>?>Bz^<;I^kpZs}C^u}$m8~4O-+!6od`u&R+Z(g``<Bw~%?%ufvkN>=W>)Q33SFT;Z{Kt(;"
    b"P$pOYyn6YX_|qo>{?DYfp3CWLD4FW2IhyMMe~gp4C&HqbRxma;9!m-W{&8Ue0{-o_gWU}iLtT^OZ~I?$_Ov&2x70xhhWpxv``U*D"
    b"A!r*L8Rl@oAog3@I;nYut81G(yo2Vp{#qt$etC<YSJBWq!r40larcinyGQK3BNqgsd!SWdNBmXZ{uY=C28#!t8$0V;oQ-YvHg6A3"
    b"*=!znivt-CcMHxom$$>?Lj1UU`<&g~ZQjlnXJ>hBl|YVux3t39Kh91|4I|*w6Jk=5l9Qq-6%}<UnY7qMDlssSN@s!XyCR%YbIOaW"
    b"d%$FJ=&aE2xHM{6Vn$I+Qf_#3S|BkTi}iPN0q3`Y<hM3AbaHe|Ov#ECgdhd$8)Rf;tgmmN^+Lx^#};eq7HEbIw!nqk5y_T;z6Ks<"
    b"3VIq+s>)9k&CML2iOb47m6R5jmJ)^g?$f7_pFDZ=SmMbOJQ^t_E+!`}rlKgVsVt|f{tQ}xqnR$sLBQYJ#WFW1YkXodC5A#F;9^7l"
    b"yBf>;JL(2|8YhOkr^ZKL_jbMNXzFRL>u#w9_~#Pve>=kA3Hi5n=H}Dpm*56)R9aeJTh;Pzg~Q0N2=fl$?4NM<PtUcpd+dflG<7s`"
    b"cDFfuTRYsX4fd)R7Qe~fUi|oRV|$Ck+vP#Q>~KDAY;A0F)?mJ2v$vte@b=&tXP3{04O?JI>pMH4kuh^iYux?g^rQrGNMLahBRVo7"
    b"IVQ5aye1`+9vz<*N(jzpwlZpak&gChxfO-wop?WDHoZP1G&(W8C@!Ud5|<qsndFNP_CR~OINIA=3of{p#s*LaNohH8$=T5f8D2ht"
    b"FVxlbbhLG}b(Iwrv@|rHD=RBMS9u~TCL=2&CiYlLQc^}%UO`$yL)%hDPC-UqK~d?s!n0?xva-_B(vlJq(vp&RcQ<&Ol!T~)jKniJ"
    b"Nj*(v7(i`JbTCeqIHWZeX`Pl7H!(4lmyr??gpCai=x(Zj@qXx4^W>YJsmbxzecipC%{^_bp4QqoeeG}hI)(*m8y_77{-DmTS9t~W"
    b"x$%h&&JlQiWl{C}RW3cRJU==8Z~iCe{Lx56TW{kQdv%k&vcuch<g9w*eAl;kwmIBw4u`|rgDdpv7JGSZbCb<o-{$OqD{;7+P$w|x"
    b"av=(WKtNHfZtjFd#VxKv@Q+jCV=1KI`sNPE^R)PAW@%+wc1ajHp8S#o(<Z&D2jOU+kzbo%*5TtrNTXH;g+#=q6jBm$$dr_z5Q?X#"
    b"ud9ozgRPB?xv`b0p{b#^gM)K=R(?umeqwrFOkx%>G#c&cD=GF=R#rwuMFp_mynR>X(W5`F-}!(4pZ|6F&s&#o-Bi&wF|l#I^-$!_"
    b"qemj*Vq%hFW{Rq=D*FDup59n{DK*3UvW7Rs^sYTny#GjCSwTi!S;j!?nS;3w&eh7t)jBpZY;tObK`$Z)dPkG|yPGQqI_tseC*Qo9"
    b"o|+sQ=<Dll?P;&?X{&qF-|?oua~RauF)=pI;XzLFyL<Zb3JRB2wtz6Lpn{Q8vha~xlv`R(V+zTiu=h^RHy*BT18?WIxm)X7>l@qa"
    b">pLI4u|6y7TWeczli1zZVefGFK5lLUZCE$hfEo_DASjQOjh!tnpUXet@K0ckj7?hj$llpKN==B5i6Apd%Ogp_sd14d3}$j>k-tAN"
    b"oJ7iHG(i44J31t!7iShVV{w7WIpw~7A>pwZp%KXe!QpV?f^fCBwYD}lF*nvXGt|{qQ$`@%V4P0NDojexk5A3T`G=`1E6GbdeWsu&"
    b"CN3qXtgiT6LrGN|HuBFk6`#M5Rn}Bc)mGHhRnjzgrm3f(uA{7DEU&I7tD+;Pq9d)WEvKX{tE45Zpf0Vb39G2MjF_mH@r&meC(}TT"
    b"y|0@UnSh^~o@FwCKQ<cjU%<Zs_)m@W&P-1Yy&mX;7Tn$dB>?cx1tAz8p8)=#o}T`^!om;B>s!3z+?>)1MjiMMEvJ-8FFS|-FaDlx"
    b"sM@ws_TDl7@N|>CwY0M8>FxVrZ4*)*m;-Il+BRo>8<_Ki{P$Kix7T4T6=E0s5dKe5ViQ+)_Sf0`^rWPU+NR=?@}#Kn)Y!<9B1UQ^"
    b"!{3h({t~)vePLCPlcPg?dU0A|gNLVYTv{<$Iw>NF@G=_b8;o}MwzsvlF*h|g(l^!DG1S#mQIK(PKxE|5Q!)$V)A9(RaeCU?N-|;!"
    b"l24yYKUI;JRhE@jl#x-ElUGwz(0s0}qokn!T;51s-dIh}T1(MEUm0blhB8xkH`Bn{Y6l{Wf}G7mQC5*2c2OR72|mswXLC~(DQF6&"
    b"+NxM*vmlJ4Kgx#Whnbq0tE#LD6XbuOfPYsb3^`M8`(|fmh6i8w^>n@h{_XXD^X~%wFfy@)`TweSAh)1kcKRLUKQ*hgFpKeFW3M2y"
    b"xHP}`U;NL7aYMKE&F<_SZ|@%SkIpuCcCk4B4er4f?`V5hAb7OFJzD1;u5*tzcmk~p*G=9L-0L`da4R?l!H<oOPkQ%}{b7Tbk&@i;"
    b"YPgVI97zgHq=YhP^u)A6ypKQRe`Y~-7Nf-#g^5ZkNTAlBJiI9hd7jvS03rp44?&^5ot#`O%}h-Vb&Yhj^k1lJt3Q{Kc#1%xQ*(-<"
    b"ld1lMaC>`%x}uD-fWN4+)KeP+6<V+fD;ZTtv@al7(}{MlDJHvuXe38^xLZ-AD?QS^I1XD7fuY5C<&)iL5$*+HuCz!GS_Fz3>YC_n"
    b"X{#Y4F7nu1N7cv0JlM-I0BsYDMNZAkvsjH`fw-ub{+*4L{Q~}NQzJtDLxX*<I$w1(LI?!#2fBbiXnbt^oPYPL{sLOzyXmQsnYDtv"
    b"3R)(8b!$I2lU|aO_wVpQo^I|P12X^_N&tej&OX552{0EyIN<R798j-w{}%6O6yWglm#?2dpTC@b`h0kDl8~A{GCn;yx0sQd+T78X"
    b"nv@XYkA)H_Dkw-yqhY;p5uq=sjOO^PN)K<}=oET%M!6Fb{gRT7!r;8|L|3#I<hg~pg|>#e$}<IdDM?^*|JI$GS8uo=-Q!Yn2`?$G"
    b"t{$ca2C8xrLjF&mNj|aCeO5>?tV==^5v}M%>wJO@EySK4=2#T&NDD{Mqfqo{x8iuuqF9goXmoCr2bGL0j6&y!BlE~8T9ijT&OANP"
    b"&Q@JUOyseJu9`2>oapTo<Zcs$ahjf)Z)j*D1z;nI{+&%#16@r5{*eE(b3;Qzg8cu<zw2N8C&nkw`FD2r6%^(#%)je>yU1X+WF=8Q"
    b"ZtZ8K<kB*-fH`m$O2{9LW_3>P2;svD{J{-`FOPn{?eF|w;~cIDtKeK4LjIqH{67f;k(Nz`mho=!V_HgTHLEF%=pTf~M28Uy^KuhX"
    b"3q0LDqR64y#SNsGTsL>DPe_u7U$mB<iKdRJqRI<}XX<jYN>Y;Y65`TNMc{5K`uLv6!#fY}+_-h~+6_0fS5#bjU@#el_A)axP?i75"
    b"Us3Y0g^nUU)RdLt+EIwF%M4~^lj^BqEGnrcn^;spW0qHyl-Cq7tMZDNbVePmxVF5!zBq+coEBD+PA*P;Nk*Hd2in_d0RKl8x~jfN"
    b"%MdIg$lWdoV?RB+(AwHg^7D=e#&<MS^mjH6_qLz&A08U+f7K=A-zenYJuL7a;6HKBzoWCefR;Bov$V3lyS&cJic6oJnJi4rp=D+*"
    b"EX>W%&&|J^efMs5ZhjVv@t`wG=NA^=FD<=aTArDk_r&=xZ}L_)dFTEEg#hqZIX`tC1z{i#&#@mJ9i5z>3HayagB^8t_p{nwF)OQy"
    b"{$4nYTVfQMnvoutl#g~rQpjPc1uShtdj&zqe4(si@LWS5`lh0?rktXhtgMo>lmdi6?5V`l$KsD4Jb85Q(fwO@Z(X~EboGo&p$3zp"
    b"ys!aQ7M5xXQsDpcz+XzlMC%!iWXeiIwHFW=QJ%~M-_pc@lBD30<S<4GximG5nMN+pq*PK9m{~E*toV}51V(yvVO(%lC@wR^E6v|N"
    b"1#jv2LSF1Kgi-~MGzb0!4|@W}VR~+%qoarD>lsGy0siOtKRI&Ff9P-i_2>D2&i~whcDMrmg|xiIg_Y^|+mOi_u^Ie>!~B$-l6)F$"
    b"4v$Wbj!%zI1oHLr9Gjj!IynJ|ApYSI*4KZXbGXSnT<07>GhN-;TUcd}&V3x5eE)iUeqd~7XkxZ^WORCd?r;9b=loN%^SFBl9o_w}"
    b"2FJ^*>QWP9eLdYHLIQw)WNe13i!+%>&^I&@m5`8<mXnfIl2uewR@YTl)dl|YifVFl%Ca(wQj&6FqEb(vh>JXW`sn`S2Y2t^x^WBX"
    b"=9QdD3yn<l!4vIm9Ml!0m1M->_NplP#6Uwan`mB{;F1?)m4i2@1zXTVtmq^gMz|wA)S)=Sg+W1<M57qdC>jMk-!+%ylo#qked(AT"
    b"Y@6n1nSe1&#+f3t<sshZ{6ldFfFJDXG&8r*)6+-5d4%|T34hP>H~*Pg;6Lz_e}iE1?C<_}{%qji(Op0<SXkVgf4}*0YcDY(8JMTV"
    b"rd5~L92}jDO;5fZA3yu_8HC4T=N4B^&pv}jC#N>I*<R3pcOa3WxAIrF1e?9X<K@+j*`<%;^GoknH{kF+To-ot&pv+vK{y2g`1~a?"
    b"J?q1Vm4?RFwyr(~vz%T~;D_}f6a6z%k^+K4ogC~#0{z4!CB!8pB&B5KWS@yi$;&+x6oQh9wyc7xtemoxw1R|$tSImo0Y4Ch61aaC"
    b"Ea)x@gHO$2z||P<Pja+JXei1G=O0l;sVBP1vSe4o3?GAdv;oCQJr=1E=c*Qu)=u`ZOU7E{5E0o#m+TN^UN|N%5|c~8WrledMET@K"
    b"c;<wmvqD_bgB;U>Y+ZEZ#2-C0*M5#iT7>$z5Ha>d;6MMqe_$Bzfy85w&9$X{osB~N{j)Q3Z@_<gdwSX%&*z_W_&@n`A^-Q=+dB*C"
    b"`3tl2)9*HhM;D``GmlQrVo6b12?>YCr{gmVGw+tp1iuRY;)nH`U-}3Q6a<IcY#!D(fPZv)aD2+$Kiq^E9G$>R*z@>Dyo2NSYdbr;"
    b"2e9GpAMyA14i5PI{oUh}v(rysqGRIL);FqaSdA?m#ieCn`@UFr0^TzzHVW;Aw6nGhBLqBsDk?56E+Z`~BP}l`F8NeKR#N(zth}m>"
    b"yo!vBl9UwimlGA0g#3T>@ae<*kMG}oaQoIhw6}j+ZfRs(x<7&J=!jGk%s=7^QliggL=9AA^U3yQu?QL@cA#lth<y>+u{g|$5#h*)"
    b"M3h7!izA%q5iT?evM?HxALUsXjmxKa<x@Oz$;hk_$5emYRJ@goww&0bhh|#JkpE;~BoX5f;syK{Uk|-~B&#9*T))1G(c955_)5Tk"
    b"W=81$=lt7#@*e{JeZYU>oPTF$Pd=?+;r;5=yNx%a@23_wyLyL%z5U9IiXaed0Jwj2p1pop@43a*bN+A$*$)15&i{M`?H`_S_71mr"
    b"d|<wNaJ+XYh{!%X<qN)sKH%>`3=WS^LdcP;YiqUjE!C{XLRw)~MwX8kIsoSpLngVqA+5|zi2lAJPo9VZUr8BhDHw2MWn>hdh)K%G"
    b"D$B_U_)AF0OG?N-0rPn*`sks^{d*7Z-noD0)*Y0WUwR%hGA<M5PbVi=^=GmwvXT%2bvZEu75Qv}DKpxkn2bC(9~#l3AlRY+W+9SY"
    b"ewb6vOZyC>eR{BC8VQ|6_RNd&p~d^r;_xMDAw`MM(T$U^MlRa2;6J7U{+484*AUO2{D<C7>Y_vKe4=YB7`^TFuX|c1-t^4~{0I7P"
    b"cTZbmcN=S{uVbjMYpAaiR>Azw-3R_%UA;6qZE0a?d}j6an*~x}I11qr;O0?TQVO{$(CHaiHVE(KHM_8K&j0xI6S$MNk3XdPE*}#9"
    b"khg!Z$3Nih?Qd*t?F)XFvwv_1E#lx98psLc|2~(q162SUSczfej~|yh`-baVI`Z?VF_Z{A*2CA+Rmk7f!o)Dp2mA1`i0D&MX-R2m"
    b"DLGkLMF@n*Q%NyNIZ0_nFds27Y0;;WLikS}+<$!U?gK+(M?y#v$~!PUznl`E6-cBwIk{;m%d5&uJ(rbGmzUHR@-L5bVrAee61*ys"
    b"uoa13Wr<i?6grDqQeN9$QQKZt)tsG0i}d#i$Dz_fy=e)=;xq~)GodIgo*EsJ;$!NnEASs<O(kC!3$hO~#LF?n+i7lLd1QP>#W7gZ"
    b"g;>Qbf~)R8ck?;_AtC?nwuY`&)}VlY=fCr3pYty&dcV9eKDXXK^scdWXlae->*ij?EIT><bWZ+UzMh!rzxjipI<Pq3!{eVV`dmjR"
    b"hivZl5!}y?4-Sv`hsOf(kM{QYdu;a3p5Wi^?%qBroU*vG-1B-A9Eed;5fdHfhx5c?kP)O{6w(E*R5*;s!$*&wJ`s_Wkdl#-la`Sa"
    b"xR8XjAOsR}Vq!8+pGt^`h(CG+CZ#~4&=NCilCo;zQkiHRA+w;85}zFu66Jz$fAL&NO<r0>R$N0)OkY(lE7-gu&ZQ>JuRJNRGWBIu"
    b"2Dzaij+K|tKuc>VOsu6+YIDM>GlQx#{3=p$m1#Z|X}IE8&yoZTEy|4^>z;-;`^jJZ8Qj0Xe@I?VBrIa~-SX(foV*iB#U-?YQP|y5"
    b"+uzkZKKyEWdS+;FxVNXPtEIlPrS5fa`(SU!VDG>93+B(>zCl_MWBJ{?$=UUR;f40jw<{ZaID~6uDHD?XR7n1O#d)Bo=RchHUl6zr"
    b"8sojQ3nmX_Ik0XCzT4mAfYb1~Jb`%Zy~FL@!=1gu{i74kF8e?b5vZHP(8#FWeO}+tcuieXL19r$Oak!7qFus*1JOvNslGN2jk^C3"
    b"#u^a`F$q~|IawKbIT-~BNts6?Vq)TgwyUjgmz2{`Tr<R|9WJgJEUq4;SG~?H=|*`IGHKOOiBtk98iDlCQc+fumjMe>mlM~6{3n{1"
    b"$2wLfqATK@YEx05x>PhP-Muc|gC+RuTyIvU7c0xVD$TPz*|RiWpuz~3WV~gVt1i}3*->8$sjDFI_@RNS0uEsr=Hp882L3Ly3(FJJ"
    b"@1!hz<ScNd^xUrIYG}bD1D(Ks@b%EE?#_<px{l`Bfu6S4uRsum&at<n9O3*k{C1K?FMaoJd2V5IbbR?$_t@<GT0>bwcjwUI@fjpJ"
    b"tS4umL7qqiv#Jq-0*9d8{R1~NW{v%Ei@UkQ+hOl=xqDpB9%uh>??Cvw_=Dp^f&0L`dU|pKI)i$G=~JL!ayb8xKRiBHUDJ@AO${eU"
    b"_<3Wz-JD2){vNJwrur|i?&$mXABa49B>qHH23%iSURp|4R80J_h**4f4XbksRMj#Ls%##wXdV-&X{@w<#MLt}qp&(AIhPO`<KpUh"
    b"&i}crxSE`}u8Kldh`o?MrYzcy5n)dwTP1pHhdQg`trZ+Jo>(c1SgVOUYs&{ZTZNzyk>2i6Sagi9XA~Ao@j!$jOelyKXnk4Wud6JF"
    b"MOd8k55*zp7CubPE#7!2sbU{cl%EAx;J%K=v7w&Hsp;3R2YWi&+8U}_>MMFXoBO+42YLimFfu%R?*F3`^E6uN;^NBt<?Xro^{MHV"
    b"x%t(x(Rql%<_>?0bFjtcLqhYoyC^5S-q&xyKDay{o6TNZUq_-mfc4teHfN6uJi&{A_bG%+0Qu~k_Nh?kCug63D)40(|8Q??W~qcx"
    b"l98TC4h_d)&^QkS!Os`+-`qeOi*~zv=icK74@E_u0DoyoSqOocm=v?&O;z(Kt-Kf3>eh*>R^UHY*#aRL1^#6XZxI+j;2)io8$^nA"
    b"b@P6qqO2k(r7SI>CM&M5rWoUCSV*#?23qA2?Q;U`asnN40_}1FY_t7rvI8A6{T(v`?9=czX?}KT0ZwTFj!C{Y2{@}Lv~jGbd6b7?"
    b"l&iLz9`Jvp{Y=K&**w$-8S0II75ryre(ARh*RI~Umz@&TQpW@fg8UyJpQtLJmL^4{`ymoNt(kE?v~bUA1{Dh7?a<J<|M&EdLjJFB"
    b"az3u}mR8uyA9hw&b`}>m*Ee{)y<^_~Pwnm>BOPp7JBB#CgLARDyRInr(@&q^awdQb=`GN)a1Me%K<*#@+?*c%n*=WdN#P&X*I&P#"
    b"p%v0n5|Um96ESYcU|+8wUtf2m8}LUX5HL(Wx&QFV!$%Tg;s}&Kt)wM4mzh^kTfk_gm9{hM2AHfNR>wq5+eAgvXkEu-wO}*mf`R<6"
    b"icA3hajs~bwyKJXJY2yfRAs^cpT*;hX<>GG!8X}Jz~3s{&nlN-ljCohi8srA=|qbXeEG&m@+(aXW~LL%Gl|SJ0wWpENWvE<`lSRq"
    b"$GB>{>&Z$!e)vLB+RMo-)W<ax>jYIG<iD(@B%}IFDlR;LRi58k$9U7<@%HUlWmXbBCM4Mp5$|oAPjsb|P|PS?d8}_sEo*7+{ridW"
    b"h4Hb1{NknM)s<Dwd$@(oug}k~fj)d>Z*1>D@^7>GJDh_Z?t!blO?_h@n=637#opiC+I2#pxVwUvI~+kN@%Hy&@)0!Oe=$FS?hHEk"
    b"uj0Rqh?<!D&_6s`$|#GEjSmh8@IWGh@!l|Exj7-MjCGyu>~7w;dH?p^NB16xiaez;nljSza<gdE+)74O54Etaw6-s=xVfr%q_hsq"
    b"f1slAEqD>|M_>X|bIU2fKQzwG!&h4k_(T4StICKQs42yH8`H>k46;KbEu57XQkNarkpHqik61?~3SQ=sYN#)(vO~(#gGy5ZiWBf9"
    b"slkj?A~Q3roJz@#!o{I=P{3d0p{9b2rz6~dUBhq);6FXT1R=0BePL&!?r5%ocekl1&g^NadOJG7Opni}5MnUa1V_UR0y2+;E{XN4"
    b"i1%mZr7cd3FHKD@PEHmUmb_nFnVkACKlgEAVSRpKV{vh7b&a#b;d6HnxxB;k)y>hauCWgew|4d+D61P>2WRvaXMdXm0pf29C3p&<"
    b"VehYR?`>@Ff?y~;I6OQ&K7!_Z^mjOj<cPlE$<9|pl~oN1aS6cz{_aSp$dDksm#3?fqqT`H(%uo~`A2u}J-&DE(fx<Hxn+fga7`|$"
    b"s_iLawpOrS)63dx+ujycbe7cgreu{d>xW8N!=<b@&S-pEer2SPKgt8IrK<W|Uh0{YxQetW@Q=qD(Zj4tA{^?d!K_?DeLktFD6*j_"
    b"rlBadkrB_LMOEj8*A`GJspJZ3czI5E1vRofJG?3{syvI75r&TUFmTtGk$x(osUU@MG$Y|$Lvi3gZqsv%;6EXL7=jO)=!>R=`X@&a"
    b"b0|SM>6xivLCL|GSeyd|Z61TMit@0`e2FQI^{>fESel*&{;%q45cUXG^T5*D?&Rz$Wd6d!1{4Aq(ds&HZF3j24(kRF{J*@S6^ddL"
    b">SAYq`6JsAfd<+_?EA0*+Ur~Je%{JDXYnKZ!y0F8YZo3tfo!w));73o!ECg@w|_)<8Q$IZwxegbskN69P9gaFySq3=hlY5g+>nlr"
    b"c4qnxHa2%}-+gfBp2)rXqK}{CWYOuxtn#YP8dh&*?W;;wUwK_0v$mJUY^iP@X4dtW)(y}rUePLgozTAN1yvCVR6=Nin}?sKimI}#"
    b"l%k{<@Yh#`{5LI%Z~*?TrP0mB<R(UROG$J+EuyZFQcH`j$|YB1hgRoBlxK%#Q1E&2L`Djco<yJ}5Q>rrNd#mZS|4K|FE1`C;O`*d"
    b"Pr@O?d{Mw3#LUg2r^HtmQtRl{mNHsfC8Mpnyn#``qGi|9sjR|m7CpBtGpRZ!xhyTdxtO*vF||DZe&zj#g~{3B-XTiROFI+OiG{6&"
    b"70$xa_J>stB>C13e|-z`na_dzce1Z<?A->=Tf3{9yoIGLCj{mkIA{~HeM>-oc@0_#7h(amAh=?KHL)RNyIVVgPeEyH?(F*$$qh}N"
    b"E$w}ct$h@71R)>@?c$U`A!FQJUF_`~%nfYJEbra9d;j*Ghqv!NefT&hrzAJOikizTq}7#Gw%0TalvZ_BHxA|(u__w}8@nfH%#O;Y"
    b";R0rllN%25KO&AA7!r#_`>HA{OFX<S`sW`CPwr_ySB%A)g8!FLTpGZC^26&3DRudg%(T#?q@2>qmWt}u%-HzsNPl`l03#)&G>uf6"
    b"_L7kdEg-Ns!9OL~HO5uX-9YZqotv_vA_xop5G+#2A3Zs<0Q@^EnH?1+UDf3^1zG*gtig_!p|19!u8!gEjyFA>Z(ntf_r01Ld_DDM"
    b"WMX*q{nYfwg{9Tym5=Y2J}$0oZ*h0`jyRlyiMO-aaam|*bjQH-Cg*UAeE_(i3xJUJc8#sCf$FB91a=pfw_MTKrInqfk2@b$*~>r0"
    b"`LM>_*x3XBf#l!Z*@IZDZ}K)axm(-25IYD5RDpkRXdSD$vAMgUr8hj3ObiM}IoroYgnFS+2s>M6D<cyF<NJ3Z|L;D&cVFbe19Njn"
    b"upn}1Y-VOra&iF_0<)r>)%pfXfKl01S^v7SafsDEO0VcexZ_jvD#&p;NO!!ps;YwMW67J>o?iPy=E02@&tzk~ObbZXB@|>d(y%(+"
    b"za~4RCWlm=Nvz5UuF8B_nNF-o53a~0m8BDz86=?vMV6$K%5uWXvm(+-9<grVKeD0^?md?lw=q!1BCG}c@#u-^dGMd1_LkS}jYI8?"
    b"Bb_a8I$H+Y8przkCI(+m4!)ik9E8pE@X*Yg;knV##ku+Ackh=MmKNuiR+m10Tw2`{^5^XyaiP5mwY9z1(fZoYGoZb9a%FQ5Vqs-w"
    b"ZEb3Sut(+<*1Z3)J@amz9F@NKaR;=t%3fUAdB3u=u(Gqf#$DOqec0du|CM#_N2rKZHoO6nA5H{u+2myuR#sQnw{;H{msEv?ybQ$q"
    b"xjNa#MTEH{U7T&L5Z0!KdWP4o3i|KEyZ0a6e~_F}!mQ{>Ov<ydc1n!Th>K0j$|}t-tSYPODzAA}!RoK59{?lD%&WF@LgCzyZgzII"
    b"CME_NY6_wv61T63UB4uC=eo9{Y&6C+pJ>I5b}dW9Ri+12XNT0~M>No*o0&;1%!FoUVpB<cJw2v6H>@lzxIBYcnH^f5NrG79#rQ@0"
    b"A!AWSD1CVu(I;wh60SBzI2WsP{$o=D{v$o@Z+pAO`+LTE+Q)mlMhE%_+S}j0>X~{oJo9#B=FQOD*yzIaG-z>Vc4_V%O#C00KdvsX"
    b"zMqHbXNxVcivvLjb`N3Q+ZX(voqur3;T<inu$!9(oNZn3e&ndcBA<YG3lmGE10ukm*f}`U_jZ1EX;T3I!!`(<U!Ya?hjs44%J%so"
    b"#A{{aCx0lYmhR!o%9@UzH@Vcp(BNQCcZ{o(T?{$Y-4*3zV~Mo4)P14%$EEA{Z`~Dy;NHEex>qI41}e1#>m3*yPfdtVOG(Pi$||Df"
    b"SLGE{m6W$7CFbPhFtc(>iN1JWlpDs`*~ZX7Urkl!!M%r<f4_I>w?|ig(^Qa-bT`Tmu_=jiFN(!6Q-UkANR>I^H3jjtMd|e=IZYLX"
    b"P38G4Mp|_)r6f53Mo>mlU{Smus4&_$H{2@{VPK;s{Y+XyPhACRZGuPH6TOinU-anY?DYKNNKeODZ|B57-{fHb<iM-xH-pn7Lv!O}"
    b"bK~Q0`ugT3CKqOA7bYhcrl!DrmS*P{XBQUVeOQ`XTv=M%*x&$vFnRENuov#`5l_hf;OOjJyZn=nAGcT6*y~$+&>CJ3&Lkz|+MC;$"
    b"8JSs{TH0CKIN8`EY#opY_k>Jl7QMcd)z{E5(lIbKx3smi$~hNw<n!o^Ouertuj(6`N{ovSB?MzJ7#DkMaxekohH|nt!(&{v)U+;N"
    b"zIyw{&3iX*K?zjWbXC-JC&Z<bh-9P_GBK%u9Fd-uRgsp(OwTB;s_#!qDU6NFNl2i+9$&yYIic<CEDa1)6yzlz+>yF_UGmO#$=iP_"
    b"i;F~{40A*588MjZECLLito)Y^w6F$xcvDeCQ&D(RaTN4oR$)X<F1a!%44l6p$|o%t9qMKs;ApO=s&ehu-yYw;t0W_7q@{_lHpU`t"
    b"gS}lyKB&Pr<G_DvXkco1aH79w`pwYn+c&eLppn_JQ3%2O#N_<=_~bA+Klsns%=q-e%-rJK!t%T24~r`wKWuCWh7$q*a|!tG9mCAO"
    b"$3GPYLJ)#=@NoA2`E`uVI|OeTpO||)I{T`3Bs)FN*As`ZwYM-fHHU~8o7$L~+nHN}92~Jh;aQ0}<#{EI@tNg0^!m2GiQ%!i^0LaI"
    b"v3Ds6i6mke@CWQ+gdh*de``~cKTcIy_0q3b?%ld||JLmXckkD?4CPW8l<*i*5Yg7k4v+K8%B_YFP-zXBxs_Seip=b?!s13+NpnR*"
    b"hpm~V*$XWrbv0cTWkm@I`KOO$AKsODa8u^~O_Hk-mE>F$?NOCUsLKnj%?+)Efj^5_mKH#Z!6pYH!q7H>jy3_VZb2w?DAqR=hbQ~^"
    b"6FqSR4^Is>?MJunh}^s`FDYTDsp)8L<mqfp@I;dRFav`lQ;^!jf`o^(pLshB<mZIs=f=inM&8VhyqOvqof@5ZH#z-oYIgeV*!#J6"
    b"OYfGJ7nVOPt*!|9LvsZG`IjIBLjEUk^M#ochRlsk9#jVu!rsB@?!n16_h4m>EtqH6e6Skmyz`5j6H`m=?XMa1%4l*l28psYvoO-p"
    b"GuG8N)-y2GH?lG^wlX%cHn$plGg)3<)jKqm5EDlvgrJdb4pwGFe>}zw?O<gbK@3t+R{j0gD-UknhU5<>r!}^Z6wqqI!=i}+!T!EM"
    b"wpLc;(73F;+UWR#ocy|+{8}olj!I+Y6gD`UnL3&n+nXBO7#msW>poXhP*;#um6d)jBdPfGvD~A3u1;<-{(clZj)L`~_;^S8V&ek*"
    b"Ddc!E);kn~Az?g2y|5t|PZGvE6pJHyVFQpT0>%rZp{gMzDk}Ey{?j`*G?WyrP4rOqmO-A#a6e3M{}AwpoPX2b2iRx8cHX|38G1cE"
    b"^m??ve{$q4L}7LessQ*;!G3Oha&BUJd}Lw?@_%`K<-_LMIvZ@~{HhD14$S<55bT|Q^8g_@fz8I&9?bkpAK9F}BZvY-M=%J%M|g*9"
    b"!Jj}J!e)zmu(88mg?FxU=H72iOn>Mfm~3q5Da<R050CanBAu+Q2_aEEy+dWC<%6U1iP6y^gb;gcTUSThK&&^~1?gyM9Pu((Q%(Kq"
    b"g{zNl-xYcAu(+b5s=g1pEio{}*9-qLINZw}i$=JnWR^w8<xyg&897x{T0PVPwUA|RY+`F-YHMl=v9>feexargUSXuAWuU3?LRm@v"
    b"@jVZ;XCjf16ikQ@@Q?Gy$NKvv5re}BVc}R@n5So$mlw&?GX#SnpwPi+bT9_v?cjtkvvM#s*HqKeP*8j>Eu|zWsv!1QOHtO@!pINp"
    b"6z1#E(>o~SKRh!cXti&8Ujg>H(YHe9nV6dxpN0L{ID}w!6pCVEesTt?U~%sK``Pys<8w=kYads4V5;BPgc<&46hP-)0N``?k0BPD"
    b"!fP)F8nnQg4rdqEXBO6gx!}*F1%Fj_3~z%y#6lR3qix>dCg)&%hrhhegP{l-^vwL)*yK`g-&k`~8-vd185m27jv)H^Ia*nJBAu{k"
    b"G#Y^bBMJ=;(oj*oe(Czt`wzq)h}5+V6_qySP)kE!Qas(U6iN~it}2!`SPZU!(VCE28l6B-%dW~RZpqHC^Kf)>x3l+fbi_Cz+#MaE"
    b"+?*{fT&%4f&CG3#47HRLU6H6bKi~KOe2lM8w2wCh>kZ}L?}-gWqkRwvjJ-YD))r-Hfwr=8v$S-zvP4>#Bh1a6Oie9yv|p&In`&y9"
    b"XsQ~jD(R~z=qgHkIorI%qB^@?!3a7rG&DUlFe|j6xBUY%Z{JLh2wQ+45aWPdsL9#U@mXR1zngyder|DbVP$z~V|r#~dU|<nowp&p"
    b"+X}w+;T*u^b50ushJXHb5NzNO%pdj;5vT$|FWBIL1cmT7|8s5gj@AVQa<s)g+!j=aKx^CkO${xyy!?)yq2!n-QedD5!WoZ2<IpHK"
    b"Cr4*%vk-qjEj5ihSN{~f`$+1cNLfu!S#@`EGBq+X$<rN|p2_fVb$dySaI~|JjLObuv?gbihf}hXGb+G;h{3T0oNtH^J{ad4h{d6u"
    b"5qNiZKM#yA;B|HNadGiSxsq`>vab(GnCf9T>`N?`=;`V2=H`z=`MJ6JA`w0aXRMPW2;*SyVQ=SdXX|EV>11qRr>AYL^TNqk&)L+#"
    b"*~Gv~SJO~M0f(^a=zIlSfjrQjemg9{4lXn{-q+STGXgDmYzBJn=;+kQ8`#W_Pt1-_%}vg}n|U`syEr}de(^oDfbF$)?%Kxg!qO&~"
    b"4_tfU<^@R(s0HF3u>qa%>bk|@1AJgE;J>{OVcO;%o(Dz9{17J0l@0Dk_#xcGoxckKLU6u0FN*ieTk}g>J^iBzk>O-Qptl<`GzjmH"
    b"_4Y&}U=o7+fVR5Y{c8`N+<hSR@JSJ~nZayHOvnl&MR{ZV^63o(|KOkiq8G*whb4do<uO{)a;nLZSt(gn(03@La7suR<t3TyABcBH"
    b"2YY*y@OW}yAUQCAgu{mW<H^3jA4drapal3w6M~`x{3D_DAdulc*a&}oR8T;KpAXr`I}GO;5#ak0hYj{Z2YH|Z-4J*uJAZ@&*2S5C"
    b"MucEc;l5tcfxhXHVXWe!fwtDc&i0YsS7QSMqXT_!`(KT}9+-Ud2K07l1P;f*h=(CMW7A_(Zw4Vc({mGZbCdJ$W|tP;tt>BZepq3D"
    b"T<5KC?rm)CZ)^+nZgETSD*!>B^Wi1T@GyJ|TnKsu=Ro+Lz4JE+qi`-k7l0K6O<B+sAOygF_Ygj^w8oiV-iC=3;0yLko2?xq<Uqe5"
    b"oM&8kDAwKG-Py_A$(G=Y(^OHtfAgWpo%`YsAJZ5OG)5C#`l6##eQ?Cg+$t|mJRu-7G&IiM%E8++fE<wl{PT)h!YMgPvB}9X35k^0"
    b"BuaE5C5l1_BK!MA1_nkGgX2O;31o6Y=*z@VQX-j@5E2|85)9*4a(HMQDTG1_izEb52!UaEpP1ml_>iD@Vjw)qh@qrJgr!l!(<$Mp"
    b";UPJ(QTa*n`KhUe>8Z8FMIEgFuZ#EoYAnsNME{ic!_1m_J=0y)l~q}pl^F&rKte(uc`qUFy+Iav??6IA0)&Sk@BslqU?MO<5Z-&A"
    b"rYd{>ggGKA`}KNjo%OBne)md{d!Mt<J~zp{e0^<ofAi|W^_`nrTL)WPN7t`|{vU2{K?}IGw|jcy=B;`=xUsgdx_|xVt^I>L2gi4h"
    b"PXYf2cOE>v_vGPy$p3dQ0RLB?-@N_hpD)}#{R7|yY$4zhj12@-2kg(ze}g6qd0v0X`K9iEKAydx_;kk0r!y{|z4=my{Vd@>{}=K3"
    b"@bmwHX&R7!_~hN;t%nbve@ul#PJ=cX4%PLa%L4o@8Wp0k;ZOhj-~RQ#{l9<t!@mz!E`jq8^hG0)e!Z?YlBo1Lg5dVGO1;JG<+5NZ"
    b"boT`Zfr9?>VxQCFvpc+28zg+6%@%g{`m8p;11?P-iz(o+hwN4WKMi;WyqP{v+S8l$d-5UwKsaDhsiGEL#^>q}_6>vrrC4|%=o^fM"
    b"YW?|IE;BxmpDGn+szU(#>h#prg@xH#ZF^;T2k^gk?cn<LgY9|%3y0g+k9T$sx33*;Z{OIuc71F2WPktk@c8cO{jIgFyT`Zho!q^5"
    b"a_{cRz5Az+9zT5f`0<-(&p*6)`T5nGpWeLt72@rCfVy4?P!3ODe*Sn?4$oizbb9}Fy+%I&_WsjvuzC9d=Gou=lL83f1ukLW1s3Wj"
    b"u>KzPlKJ`ny!-MW&)&fIyx6~a=koNz=C#9#$%X3BXe<;|i3Bn}N6u$yq+(=C^S6Ke=3oB%|3G(A3ug{Llc`2yMZM0c(>emdtVUx2"
    b"7Sh?V9-&Ia6I*Oye`F{(cscI#C;ffdU^p8J!={)_MqN%wV@Ti}pc)SJ2fX>9cQ77-eIe{0jE0I4|4=Gc2zsljc-&zwM+2jo6repe"
    b"keeDT&Q&Xm6B7%y(WS|W<;n5&OP975mmux0EiY{?EpD%@TwhrMkZ){X-&?=3v$S}9@$${ht^I4;TTt73H%<<YZo}Ahd~z2sKfQP7"
    b"<j$Sj&>~Lm!4P(I2jbC#mrowQdGhq#^B139zWVa&&Cjpj{!(Y*{og@<pb!A+v-KZeO9Oa$`{CDHcV9ez{pHOEpx{>k9N0M{0*c}{"
    b"5S9<%VBsTh`Q<lQ-~E?(4K3#NPkT4+UcIt2Q5q^|GUe)+T`o4rBr-0W-i0BekUeZx;}73||HnW4>wo{3riS)tycmfL#1o}JAPxC%"
    b"G<s6mnp$Z9|F4iJ!;zwhFY6J?9j;U&JDKta(t*B&*9~hv5+2HAK;bi9XWsAa_j}8!SUC|X$3o?JWH=ok%_PV2nOZJYO-4sk@meOC"
    b"3<f6pvvb44mqtfsD<xPj*GAT6X4WswZ7eKoEiZ2^uWYTX?5uC>tgT&JT)4J+Wo2@5|LW$AYuC5e)~+nBZY(U_xO(+ycklSd0f2w&"
    b";0V^!<CD`Ppy1Bw;mMuj)6=8dH}-EI>>uAbd2s*UbD-eq8U8O`eSY!s%gfh4J$m->#aTP}9q_-ut!MkMUvs{G^6~GmfBo*4CoewT"
    b"y89APefQ}%u>E(Ryn_{@jz5s{<+pcr7JdgG=7M*>K6?If|K|Obh4rz*VA$g;#A0EGRl{S6sCY(K2d4P~;@tNazx(#ww}1Nn-~a7@"
    b"{y+cYPyg%RrY>KPM*6+pxIynSnS8n8oYNIiDNS~JP^-1s9U-w$A(d$6Dyc#;U5LjAlgUy#RZ1r-*^JkyErk4ok>F4~Qb|Nd@|p1h"
    b"C<zSY#p&wMbh$WD$j+1svqOV()uBrx6=(sAW3`p($)$<$)tTwl+1a((>CMH(?X@f0tE-z!i;(;~uwP!f0_8A0y>@wNcxVJp_Mr-{"
    b"f#7W2*xWkU**)CdgE-p1d2(<JfZsm4eR6c`<lxrrqtlZEpySS67}Smc|7Q;$)FtTglebTwe>lDW>gkJ5PzA5v{`?hffE{o?+yDCZ"
    b";~5LT$LsfXMqu;m{jbm8{Cw;FtNTyi*QxpV_qQMGEWD|&zrFqZ+nZ0n0r;;z{^Qx3pJ8ygdGv67ZFjshynJP+5RYX70gpke6>tP("
    b"EE|u;AsT^#hVQ=p^S}N9DER&lf0(?ypU#f>{b{2)U^07cj%Xm*uhZK6!G4p$9gLI{KHtKSFP_X46Y)|iHI&Vc3=E76^w)|-hhASz"
    b"#_HLgOOF=^rpm?1(!izB>P&fXZe$43`|{W*tP8b~m8r?)$%&cK`ex(u<+a(FjZ5=aW@k1b^Oqp=mp10-udS}FFD)<3%&lHtyuQA%"
    b"dvz0}=3r-kq&j}EyMGe`hB0Ua*LM$g_YQXIRd9S0=Hi=2JNrkw`^Wo-w{9LE-@J8lbb9CZgS)4X9zJ}zfAij*J5TRFe0_4~+0*AA"
    b"pTGPJB><Rz4Itv>n|i?JD-o~G4(oTJ1m6Dwmmuj+Uwx^=UdR0JP!12De>ymQe(&k~S3uLpzrXrW|Ks-OZ-0LB>hrzFZx4<hZCyJm"
    b"4bKhdi{(r{7Y>E&cAHYJ7IK9YA_ap+H#an$YxwpL|Ne*n`M=No`A<V*8y;^A3=bGdi#2GohZC8a#|v=JRnn2UQlK<25Y3j1cK=`^"
    b"J`fELrIOWLrdH^mtPVR2rqOh2ET5ey4onpLXR777(UJMF(S@<v^3=rg%=F?!eX~A4zjkSEX<}@BZf<6%44QNG@@3dVfbvg|j!jgD"
    b"FOSx)OpR~U%VD7o{wB!&4&V>sb7O0}QmpK6ZSP;Ze)IYsumC3q+q(zX_aF{;_78V&9PJ$(-#9t~3J!1IKE88$eDCzuL(re&lgG!$"
    b"kM7=ob#VCLIY`i}x&+l50U-Rg4mAYGQT_bQPY|H|FYBcI^y1CW5YJ%)&(yg%iw}Q?{aO41=Wq$IpFVuMck~zv<ld9_cOJeuIC;9c"
    b"2^n#xRvH-@td=wV37_Al)(ZvlzyA3z7k;?Vc(J*qsqL?S`R-r;<qzL|^R3kp)#^QJjooB)*?VJFTcj^En2x9B%YBt%F<+{b#-`%g"
    b"lBW;kC08p9Oq5EXGsD?bEuRVd!xIDfnaa?7tyWL<vD)I)#NxylwA9NZRlpXAn5&J}ilu6QVR&G0a;P$0n^+hbS(~0(o10y~Jnzz}"
    b"ZC3y0(#jUJ-IZ0)c>sTB<0>ToPQ3)KeyxK2t6Mj=t`GJX_qMk8>O}0o`QFCn?#AZLZK#DChdVc6J=!}wIXu06eDB)!;r{ON?c+zc"
    b"Z#}wq_r<;YFCRU6`{db&hfm%g96x^i>^*St?B!=D2LS*1t1l362~z-UK%-y<@rNV_U-S$fI3wa&egE_Gx4%5Ezi_UvAULqrH}&NI"
    b"0*3SS;p?N*XA|?Ai}M@MEj_`U-5ryw92}lPs<aBkMl6=z($sPOT+8`$jpxrbUHGB#+>cF-7h8H{#?iU`xmsm;G&ow!4peH@@rg{n"
    b"Kbgwrilt~I)Eh_*W^<K+Vj-O=Br}8Q%up6;E13^R%Gv&M5-I{@f3V(FM~4?ihnFX6t5f5kFwkBh)@G*H=Vq^7hTm)<6ijSfUVyl|"
    b"xa4z3!jXQpOsm(}m}J__*v$Ik^7XZi>sQvdSFZpCdz;%(3ul;Lzp=eLJF~RCwho(mT-)8>+S%WP^S%9RyEm`jINUqhxVjJP@y*lQ"
    b"w;r6HJidG9+5P)3@7;Ux@X?#cPv1Xz`T<l3vK?4>22J_(KVh%0XYu6uN5KEqofr2Xzk_oys81k(6o}V9J$dyLtp6D>a6!)BfBFHm"
    b"$ZQYVdgB_clS<(`TnRxBNO+7w7t543lRY4m7|>V-64gzj@^N@(XD1PXz@Sk0_EuDLQyWx7EoWaC4OhyQNV*VA<oklr>R2tGPY+f~"
    b"$=tx?<?YR**JH)v>_}~PWEgtuWO?xN*m$WhG+U{FrJ1Xi7sqR0SC%HAy-q=5U%521Iz0)<Ujf+9?9JxV($&SqElBm1)m%8bG&7gW"
    b"R-LYx*Pl++|6hNDBh@LpE!bZio2*@`von8bdUA2~($dcQ7KqR8Mt!Z*0c<QTZ!fQ&(X;{Q*Vi{UukNm`Ub}I9|8W2K*1_q?(cL=!"
    b"w;$ET|NhGd4_`faSpVa<$7g?n0w6>FL-HS-Jh}Jq4P3(E!^iI)J$e85*@vCOhxL<ZAHI%ek6(O-krtqS`jv$`9iLY>4kqW;g(AbH"
    b"<=w%N#lq0#{_<?Pf5Hwks6S`*WS#!JT-~cTdc-oLTIcFfm>FC(xtm9!@(}F=5}89JvJmaKphK}R5}2#R$^+SKc|4IX#rrExZ#b69"
    b"FI{`Ee&fZJo3GaPU##xESl)d;SF6ETbZLBiVRCX|YHDF(a&C5hx-zspJ+m@13ub0zdKz5K^3?e9)D)O`KpyZ17C`V<XQt|fFn{Ul"
    b"<%QLmIla!+*OySMZGFLXzAzGt4;qYqt3B-WL|opa(HwMp<E8RUUteZucs@Tc3JC9P?!XVp=W8o-ixX2T`D|fraSi6L`NgZ7>)Tt)"
    b">(^G+cQ>{Vb`OsaPLB^yPmb@My_0@^@BWMXfd8X9{*Ru#t5?CZdKEl-`RVz~Pmt|!xqtBR(POyvVdvn%qo?m5JbwG&$-9%gFP1kB"
    b"CT7-`H*OxDJl)>EzrBCYA1=t{mQ;Uj;p%Z9QdXHF`QfEZWig%^ji#!BSkcp$2_?#AXWZt^s7yhFHKZ{Ixk5b#OGjg<RHl^4?7`w_"
    b"<y7zLRC=N^5Xn{tMrWh>kyv&pT?8H9pIp8(I)8la`0e(|Tfl#1_xbW!Obrdqj8tc9qjMvppz4d$vsYHG%#V%L#lKctngmNZvpQQ3"
    b"=(#IkFX!sUeq(WIWfpjug3<sL8ZVbUzP!sF561G*WWnW5f~B>)qJeNWR~SiUs~%s<;YsL>0hc#zw1!;X_&|BGe{d?1t`1}?iC7^N"
    b"?(ff!hC-QCwo)jLPmRrPUfE71hDt-TI~&kIfRXKmh4tzA&DGW2YHb<H_sZtM&BF)af|gcq+`jW-bLTdIe01_;d++Yv!F?!!aJ&Ku"
    b"kSk8DZ5#sZ1Eo2$$v;$GT)TQaIk!16x0%k30KAdxsKc9=>-^FDOdvU0s9wsKrur+3gSCxZ`I0+ajOQog*_tm}@n@!t?!4KZlNmxx"
    b"o>pTDD0E(_!r5zeu1#m=htuQZ)1FwRJbP4~KbhTlw07g=+KpE$doLEQJ)PTlII(=UGIOwV`hH>isXIQuy!&Ex|K%)bJB+JS(+d+5"
    b"OViVflapKPSAh!ve*wg2W@ZUYCV2btv4zoUor38p-~#&W>h#po_~`ubkk4e!7RD_0aIZ546SvtKRH*D`d)RCZsI^YH+L6kXot~sp"
    b"(`$8v!_h&1IOhvydOh)AbYP%7-Cvpl9Hfd~n=9^*4<+;Cx#Hw-ZDC|`HIW@HRWDtdU!R;@UR>KL6elh(Uc0(=xVnDh^3u-y^3L$s"
    b"%GmVA!t&ng)q|PKTZ^mvlb5beUD~Wot(8WXN+Xvl<13Zga;dfwOiz?*OX19vH(bmP&QzwZ#&T1^_;9v74-};G6S3?_erR@Re5E+H"
    b"njN|f%6#zP)4_w!hYvr)dh<bjy>ajJ#=+}oal`CL+kEBH)QzkAPj_#<-aCDN{p9`DF(mfu<-HfXrys80u3v5(zB!Ycmk>)k&nt7c"
    b"GL>t<2z&{Ezp(ub?t=czk57Q?EKW{b29U?cx7OBb0|P+BSI<*_lQ1#91Quv~Y-MT+N?>hn4k&<uYhi3uC06%(5;jLLldn2G@j$HK"
    b"=g;W%K8Gu&(e`TeK7T0X^roZ=8?4FfXf!z#3Fq?tBk_0%I-1p$GTWnt@>DRKv)F=8Pdb*Hbo=uIrP*BnSbuRMKR6prjZDm4863Hk"
    b"%GF|-N-{s0gmG|Wp<G)UsLYQ}uh(WbtJCYl<7*=`n}Z|EBU4vOwbgw2a&csFWcun*ZEbvhJ6)K}6sGg#OYwo3RPk~+H4OZY&a4mB"
    b"7Hc!>mC4o8=wcC6u`=IZo{8qB_U?Yzzw_zFy^lBUeY$xcHlOzIemZ>g)5()xZa@3=<moRr?tg@5>T&18&h7WxC-nf#A*FXtKWrVp"
    b"+dO)^e(-wj=IheT@x;nKpkR6Dd91h*&aX_aJxEoruk5`9z9t6;XNQL`gZ@v9*Gph#c4zZiE)rP)QpU%Y>lHD+I57_FKrD>bEhyyt"
    b">~PiR&+F@>T+ZqUs5A~pX<Kj1<4dOV6>lIDjuj)x!CbKhd9F9X11>g4q0)IwHh*6b@;~eLr;PTf-3jcZot}i<6*t==(63XVnW-VS"
    b"f52#qMiRr}SSi^*>5r5G(PAQ33&o1jSSg*aMN`AM;<PVZDpcmvh3R5>u2Q=^G`di!EtE$W(gTx`^k`{p4el1J^W~And~rHEFcD9c"
    b"AzShztNG#8!LhZ<^j2l|+Ti$lVQeE&oJ|bOg2=${6HeDopZ{|B;AdEGKmP^LhB$cm1>)%O&nM4*J$?T7{jbQMzORFShX1u&?;u7O"
    b"?m}+E29p2MwWmXKCy@ETLT&l(*z(=W+t2!PtDsBUC+~nAAZrGE&hYR;J=-S%e;{IGX({aXTpAgk9j<`*%-2TdN5KnKW=jLJ<pK-{"
    b"Vvfk&m-qCg&2=SDDpb8ji{I{uz$FZNp;&=0(8v|$zF;boE;`*Yqb(eYmqYQQFOm<%2A#f)T;ot{Jz}v@t@qizS$||85Xtv?Q}Nue"
    b"Cz$m|OOT(T)Tm1Dm+SguDsR3tBT?8AnQAOq4TSQUJoJ>|c&d^uPC5FDz?45eV)qq&(V=*z7EO;EEWy;k^gwwwo*gTeXNslS%IM`v"
    b"ZGNCMohwWfMwZiq^U>@?Bwm7gER-jssd6kmG&nrlUzrC*N|ol19({pquVa3uJU8!uzHuKmU$#!(@7?=+`1t3YGm-fx@+bey|F8Si"
    b"{Z|`DZvcM?s0b(o*vxJ|F3;V%diZ8^@pSX(&DA3)jaQ4;pG{XP)7A3yQ2Em6XdVCB7))4Bi+!ekGBPz(ni(oh7W31k!gw}qQz${$"
    b"4JMC3q%~Ule4(6JV%6xpAn7(|EEvg{Z2<~h5=|5>R&O<Btj1L_H6gAg6kXy%(349f{E<u|Q^^#@-M$2rfG=2pO7Zq3A^#zKp?-I8"
    b"Ae<-zESdgV0uUY;1uK;woQxz#z@Gr%U;<;QN;F-y*dy^wB^)m%bE9TgT5pYcLS<j1?C=)@$+37I<b5QPo63|Ha;4c!|9G{wI6AeK"
    b"9GDJfrv`=>-TrJeKNd{a!r944sxozH<I1&z?Y&!bvoPOJ1KKx#hkYOP=WH{*@dy~%zWo78VBz{Rz<=j9umJi4h45kL4k*&c{d@56"
    b"r`>xW*A8AU>^%S44uF@dhp#J_Ze?nFYd2r6-T>$MY~lLTnT>~2<uZ)A(?dg3<-w^^ac;N@vSYWoCi3}-d}g{-oP~Z~DZ|EW_GvV|"
    b"VyRIg(SXU+Xl+WhRjqT{9085d6HS*PjiZ^NUT;j;W2z)IlUa2oVPtdJE^owcvw5txK8+}<=VvV3yh}Qo_2<I=U^oj#$O`j9Fqh1h"
    b"1JQ!VpK<z9{_sF<5afDhpgNz-R}1Bd+(0dysN@GHB8jrylQr2w-cTO)iTs#9R`tcJq0|Wc0ya;+FIEX>Y8r#z9Vqz|Bcb#}C{-I6"
    b"n#z?XV^Be<p;)>)KDhvc_}>2U&6~$p)~?J?O-+uB!~%YmM549?%-(*$`Py-vg1x(+zk&||@UGr?b@1?~tuwXRJbt^p_Yx#!eC@%^"
    b"#-q#I&$n*9gJL;;{L>M{qn~a)`T6+C&%1X&Zq?=JHKcv2vNe14(dfeI@B$d52ji>vBH?H>6age+p%`pnjfdk7r!O3gM8dITJd@27"
    b"6$+EX6_v_OI-}EI@pwXMjou?yT9q2NM(=jIqk%{+6dTYOyb6`YAITLXnyH+6zTzhk@MeciYcd%u7O_;=BNcR!SZuK_(_eBJ4FQ8F"
    b"VUs4U;;d6%@araW&T7gtUPzU)=~AKOuzKRDlFy%VdsE>=HIc2wGb4#Sl)z*tS<Vek#B-y;L={8>+V{ZVcse&6PgkM15~)(YFjgo{"
    b"Rz@z(FKjHWZf|YvUEjX3yS=-$y0kPkU4MmG8=M%-kCcXnhbQyZ*-ZIT|Hx9hv=GRQMe<|$u?@fta6W$gGYCE)3F|>!j(*y``w8+N"
    b"Hvd$oukqk>{h6~kcnFs1%l`e3a0vL{e)<bsLUmj_dAD`^X8qt*xUfFDbXvJ|JTShmG!M+w#->L`r>d2)VgY)=ba`lYWF!!ZPZSGd"
    b"1N~utI1(SQI|6*ZoWYiQ0%?GqE7J9aGfJ(~VD3|@EM{Au(dg=t7~pOooDW5^6B*@9(Mh3F6iTr~DiR90d=XD?Ht>XeR*#%1Quf6M"
    b"bq1|ep^~e#O07vGQ`nszpUc%}HwH{S37e$g(-ecY!GL}!Vj2otM-uMQgm)?*nJGl(M+WO}U&klcE-x+5E?ikyU%9ljI=8SgJGVAJ"
    b"zc4ukhGDKcG+Qmrl{2%Y^k^zDnv3<vf~i<Gm9HfVQ+<(=%aaW!hC->a#NceIFqJ7U1{1Y#ekM^_aRrAKuRl6{{ww&L(-#nbzw@#l"
    b"cVGPj;=!BW&f-7ry!bnG;oE1e`HZHY>Sp!PS>`_mc0NOc21Pn~@-rY`SEt+WVGy{q`DkVTd1?0M)uUJa<9oHGI}_#dRHZsq9iA8}"
    b"4fp3K%B9)S(Ri{y)z@dzI{;*h!>`iX<SM(};iuDueW9FGX?J)NT7y@vv9ft`L661mjP?bR;6hD$OD!X>W%L4(NFnDc)Z%Uivq!>L"
    b"XjG<Nn?$MTQ5*PDl|<L;^f;A9i%_8j1`Kw$NU2wv+*(Vo#$=Z1Y({q+EUnd_c1My{Um{+Zh~!7&17nd~Es=$OkqSnN!N>r(BbP4|"
    b"h?E@8gx#I&^Jjg1`9Nqeks9@QGLh&|vAS5OEEGmo(&fcyb}F123nxcymO!7sKb{$L`38KEA&J~6Q+u@51cR;Na5OxQdSdksWHo?)"
    b"|J84g-u=hpcmDzF!?$(JPoDk^0i@i2^^f~+egj5efBV@lH|vuE)WYZECqIE}TG@XAEbQO=2$cd<!bd=qV3gQBeGikx>i+Ze@aEjr"
    b"hZAe}E7{C=sWefkP7V!Cl!t1Ag={$Na0X$RWiacBsW*EJR-eV@w>d*DPYk+%TxAnVta?iy+#-^=(2@0KUsDsxs5OjbWaAkXhs!nS"
    b"#Re_kpcm5lJ$j=?Z%`;SQjtuivDno{y~1FOWQ#hZK`NJWc`TVmk0En(Hn%O1&^r8PUqWv37=1~e(yn(#`jRE1GpMk5%za6TG3fM$"
    b"jrN30;n0}^8f~9OA2iuw4tFLPt;Ew~iR@IaIG4>&4OEx&<@scGDij;``HQ{owA0rgPLD@26QS(1(UEor3hDBk)eBR($6$-XKP*qE"
    b"r!$pwuD<RVVQ$@jIl25C%p}AT#LkPwvzXt0zP$hP=yBbP*6rxiUw{ILlQR~e`GR)>!vmP#eg<Z>Zd}2C?%w$bW)%jm<-O<g*B&qK"
    b"JgHtfDo!0#GO2PVS;?jQ<59UltkKvlR*yz+r87h_rNQM1lDjz!j?!QanC(Hm$s<!)T;7<|6LmPkZhumvcd9gYUpQL`3WuZOfry^X"
    b"7wGkTy^bxDFjQ)hT&I^SMOuSaty56gJ!-Q_s#S3%QjOK<a9Bdoki%h;s5Nq}UhnkjY`r>%&*t*<1^xEEpr$tzNanq<exu#1w)yOl"
    b"fplq%CzNW`Zk5KTF-HRND!3g_q~ho+^ae{BOG2p&Ds_QiX403KaQO?~Xa#IlJU1Rp)>In5TI(~|!#ZnBs`gUoavE1dqf5CWGmk6R"
    b"8hvz%kj{`XSX$__0OQv2$L(A7&CTDv&{wrTeDnnnK7RBWlK=SWFE>Hn?|g(L2epS4TEN#D0T+7fF?5ihK*#EhxGqXxU}V@hc(r!p"
    b"#pIRyW6Sj}P)fy<e!o_2=%xvHJsP9Q$>m6-GQHX6hlVSW8|7*XPoM_br?F&aN5CCOs|>v^U%b~73PrOXPgJ2W4+QwdfM6&pr!kol"
    b"VYfiUQtOpEtw6x1Gr2;AN~|?$4Q7qTq?hYd5|y$?(!&u+oi4XCoc8whYISNBhr#WEZ}KSg#$Yt!@|q=jhu#^G8r?dBI-Ke^`VyW*"
    b"Ay*!wP+3%(l*!YHBsRX-qBF--x}dc;ZTAj1{euuHonI_>DRg}*tzV<>v)UsTgIA{u7)?=|J)zYHRT?jcBV)1TBmzeyGr^oL@6i%*"
    b"Od3nx)=r=@)b+Ow59`hcD5(4Y-}~(0qp#rCQ9S{jdGYJ*=k*40dH4BQzxW02epMTYTTgzPSi1*h0>srnb>@g*j)s|f=S+o`_nrX-"
    b"d^TUAcJcYLHUwHI)@zJTn=@#&_i?#$wZ<k<SU_R;B8|@AVsYi&R3U-PSL)qzl~Jm8izEiSGwd;N0Q`(ch{fUfJzRkVx-1SfUZD^u"
    b"WK5|-ptBg1dbPu2>t^vxHn-c`>kam~{XSP9Z0vOfLT-&gWzg0?rqro4CIbkO)uy$$JvLuRXEv#=UY#@SjP|=@x!lk=vZJ#T!=SKK"
    b"9UTM`MU2I>N!<b#ALuY~xl*1$#+Ml78t5Z_K3}Ufg_%q_gC^ndG$aC(P80R?=xB5inZ%?J=^Unj&y&%pA`V+dr*P?XDUrnE@(jOY"
    b"{`u<R$D3bY{+zj*qpvVN{&EcB^XPLO<fp&v-~aqI{~@3egZ|%q@TpD#IH(8Eg+GGqe=Py%&OpS?`=6i+>Tf|0Ud~;8z+i|;M3z9P"
    b"VzGKGt}vM<rqV^7I0jE*f}97>L!t;+0*yv%XK|z^dq5^L@I^YFP+>HCK#sCr?x3HQa7l33PP0iO6tl%W)E=prFBUL_5|K(PRf=V5"
    b"nNTj1XbcvsMPt(0tm;&}Hx<&`>^h;spoXzI8FhQi{2sPUEfGn1Iun$e$l*|1opz1Q?eyA>cB?>TiRTB(6Z1F%rJKUz&;=Z>g3D8K"
    b"xUwFRO4Or)p_@gbal2^@GKGNY#&?m4I2sX4W734(cm}qUM8MH-7(5Y2VpF+dZjVx`lkgN=rkKy*^XNi0iN)*|cDCVBos8W(AHGV^"
    b">i&B`z7GDQF9(qPXL?c>pELY#-v0=`==jMmFpeFciO=olzZ^aJ>Fj;Q&u8ZUr^3vwqcgp#KLekwo7H*=KqJ0({AOYMu|#1cQ~45w"
    b"Ng~tI7!o#LX0-abLLHr}<ckdqp4@15$yF92RR~t!XmQgRJzY2^p3G;n`AIvu=;xH9QXCGgQuCQCl2AyOE7>SKwTr~0@)cwzpC|4S"
    b"$u&B&&1Td0I<#7)$n8{yy*huNk;Y~lT`q}MW9l`l4XR$doXsM-9V!<*;Mcp{db>pg%ES`ZyLJF(k^XXJdV$5}O63MFvxmb~(kKEF"
    b"o<YQrD0oUYfkLNp*=z+=E|bh8;;3j8p$pZ8ZpU`Db>gwzOty?hrmIv2sYtGtX{BPV0&<DUW)kV}4TO#^bZch^0?QCs0r{`6FYmrS"
    b"%l!KOKa>A!4qw0hcJufZh!5mHjAI+e?*L)ww)Oam|I@SlzyGmL*5fZg2Rv{#Bh)MFOoiTo5n^(se6boRz+#y^p<1c2GWjY&k4~+1"
    b"kf;J~j~;_#uz6~O*+*drc|r}HAq36g^Hn(~rQl;`ePHhSG&W7HQ}bjJfdur71B$JYFePjfmrVyF+Us@OZEA-@<Fkn!Mq$LK&`Bvq"
    b"y_CVGY0Vm=!{~$?3bEa;6bQK*HBTXDL)Q-Yj2@rW>M->7DtrOE+-MCX`-`K~EEZQRR!U_S8bt`Wb>q9aOkvn0irXYQy^YV2aabZc"
    b"g-yT^2sjdz!sdw#bh?;DW7BDT4okpdNw|D9lftKWGrLJ#I<1F6qR>e6E+oFSsiWZ{A~U>s27Vo-^@F!xlmGAxw6B@`H6VMhpS-C<"
    b"{p?p5&2BvWGO_;X?DCgbWqa}Zi}i!ozsvsFM;?BLTVJ~{d=)SV?i5srKw`7_YK6X+$`G)GDh6A|<;yLOAcrd_QTXKgf3>D!^As|b"
    b"nZ}gJ<X|OxSu{q*N$&UYLM~NT7rL84g^o?<3w36V$*OS&f@V2Yqmh7~5GXXa%WT()tVWU7XY)GbHa*L1Fv^5<E|<fVXm~P>&ZM-O"
    b"#TKhtXOK&ka)pp+G>Ge6!|K#%;5&6Lm)_yB8l1jRwv;LkV^J6?fyyG&sRRat%I(JByD>NcgR2zvh<oG|5(|sO;818fnNFuLyU7eH"
    b"RY2|*FuLg^TsHwr>}*G)+B;b+j*!P?F<Im;ERQ21fi87+bt2F$4Twvd4-bBS+rPH^ap(4@uZHK~;r|EzaeW0kK0$6n34ktv3xZx8"
    b"E${5z`?PWNc534h<Ui=o*Z9f;C=WdIb$@t90W@M1n!@KRiI5K*na1Gcid15`2}@)XyLr%R+d6P!iC!T$kf{O+T_ohN(sn}5Me!RM"
    b"93GcSC(zjpJdI9b37mGBM&9l6_SqCfwNaz9Xe0{0R4EZDjA@S`<`MS=Ts|w;YnGZs7^_L#O(n=Q;6_Dmm)v5Li^M{W)v7d^O<JDY"
    b"$d$=CLZznH(gV|&QmZmsO*XqZKQf&jtl-dCEV7G$?MAnwkWKCF4K1iv6rmHx#bG!E0v+E??IO}C94Z--!pfoxyNOJR)S@%`aTq$f"
    b"lZeOCp%+kyR31knVQ^wLMPDf8b_b0rjY6j7)5W`Y-UBkwLm^Ao_C6l`mz@7E@wpxkKOH{&1o$64`FZ<xU4ozy@8AFQ)&G2zpj*F#"
    b"zjyb;*wQUT6Qb#SWAlZJ7tc2|H8yo2+i?UsnZ|=Yizm<s-E5IW!{jJr8at0K6Up?DR$RV<L>00*GLHfsGhm`7V#v%?>uqYiLaC9k"
    b"xKx&q&l9n1c8S}mlFOwQ1zDmL_sE1YtxTg}7@U3Jc7lGByU*qD^!hYp4IeAwk)<LE^azJbqt;0cMyX1#G+M#8NOfAi#lV9)(x_QR"
    b"lg!(vxA&@zI=-pb1>&C=D5*svpPK2{3uHotfGKcUy-u^!W6(P#90P|cB9oO2O3LeyawHTijYeccaxlQQVaOOH5#5f*<5*N2T`rJY"
    b")K(>%YnKWGzOYrmF-w#(f!t&dADoH*;hF4g9(?-$A%9j2aO<D=AKd>~xBc~Z5p^&6_1_f0$-$$~+b8d)*YDW_gDn>t8qZy9zHq*y"
    b"@gg3Dpb<OSbOM9LVDbb)Hbbhhfb+Mx0!)q=jc0-=@I*4cSj*(fbru(cBZr{?OJq4D?Qt_Uq$inVRIrRzmqREPa)ct0SkUXSdBZ`c"
    b"-x-Uz^<p|$pdPhStQ6~v3Y)3N7xWu-ilE07i~BtWp5Mr{fz_g6X>=l+LnM&!RJMS~fF>(o3VWm~F&{jXN@+8)p%KXBJcnIwa~XA7"
    b"9-hjr&Md@o{T8Vp>!KC>e4mo7q!QJ1id{hGV7h2146&n&j70Yek!gFkl1ad}VQ`&fLKl@r<pcOwB$14xX;{p-Syqf%bAFFqru3Pt"
    b"9=qGEGlqj1jYKU|*ucZwd2#mU=giXoZsxzf;rX<C_dN_yvm5u#zEV>w_WZfl=H|}EMpR>SXG3F0Q)64>#g_Kww$`R*WJ@Eiy_teW"
    b"P`X;_xE2wcB&6eItPZW1s*_R`0)k8~l&R!M3|X!;G1wwRJJw|Na)fHIpq&^Rp3)<b=waGbN`w(DDrUmD<ekK>4hptQDik<<0bew3"
    b"b-UF@u%iN@R2odC6ZwIBK5cc{m;x?1JdI9bw`x3YbI8W^*=3<Vvjg&3Lo#SMdJP{GhAU)KIeaF_pT#Ow_DGdHy;-BRzzirC_s|@@"
    b"Dzihc(yN_dglsBd4?C3Z*I8^TzEDXg8F&o96yJ)#wV^RBNIVKl!H`HDXd)6zKy@*QjBZp{XB(yqML>guN{tj~bKP7aoiC?SOhTcS"
    b"&9rH)x*oZPClIp*Tq=)*#&<NM+FQ`)&mq41Yr|i^J^$^WfBfc8fBW-Uz~-Aje)q?J`|gi_`0g)%{_$_$pKoezgJz9r!?d+ykSKgR"
    b"va6w?g+XW1sN^0oUoId?cr=g)rHEyf5#3s@S}qCNRC)nf*MoJas1_wlE#+7(>K=uW#_X}XgA$clEYk}lYA#PgW-39EFc`8|4rz~x"
    b"naCC)iqm${Oh!rx*skVQN_(?R+9OrSqp_IB=dpX-4xdM^QQLjNU_2g5Wx%#OJq~}^?{}(#9(}+naGQIgL8nX4l*^bpC5zv~SE$8Q"
    b"o<yb;+uauMITE>0td{X)3ZvcVaVqp`wo=8dOOQuvF$i=TX(%%wQYcXk4d`Y>XG<HZ34v&6#$rfBEEUz#hQ*LkZCFH8d&~L8_U4X`"
    b"rZ!A_7peox;Hrs44yv69PN54$!eK}ZItMHhi_W8w!5!&|ow$w`Gzx)fgHJWLwKTT2G__KRq^?d(Q$us}#g>M17tWn)Jb$s3Kw@-L"
    b"ITRWTgT*&CcYOPOBUh{uDot{Olg8rfZC<OZPc7$awPKBg(Q8&XR1~j)>eG_^Mpnqo3p>;vvoc^+^cjV2lgy>(I*bB3OQ<&5F*w?H"
    b"-(64}olKSpgX4hP?_n|`dQ_hpZ{;JIT?lIP1q}h=W+5$9q#oPSOGO#!T?S^ChK17dsYboZXw<|r>FnTOIGs{zR4TpR>T-rt>3BAi"
    b"$mOE(P&{al1s#Eq-D&1Z#2kr2Xmwgt;B}NryF+hrXdP~|#io|Y1qPeZ<u!UeDu-2~?IBu>GP{oDiDjd?B1hQM+R)PUV?)b@mX?N="
    b"&W<huj?vkM?m(c?C?X0VZ$)>ucj3?^WGf1Zz;vRB1OmIg4TD1BuwAr{4m^V?CU<l3csfi6?M(<4jf+HdqFRxtHY5gx#di^D3?8(u"
    b"UVq3P46BT0p%mchvpD@$cd$pMp>f1YqeEv8TttvAwBRo^cj@eYdmss;xKgcDsWo~z$F7sPOmdG|6|#vvdXC@3i}y<NK|`Wfmhc<n"
    b"9(~-YjJPCb1=(ZZD%2J<jt0sP76^x@Ggx9Ci`^${jp;k%Cajd)LPB*oBvd87(az{}vd|7jr<P7IklPJRjG2j1;M<gR44;S+v%7mZ"
    b"6d8}{v>I)8OC*(v<#Ki~H_%{>R#zaLDGm+R#uNPmz)?D%cKbadr7;k4`y+0r-{lW`y?$Fb5p-MSI*q_$*90TpUb{l4mzdQw7$1^@"
    b"W4(b00oT=Zz5&^SfNY24M>e-~v~;vJwRHg0?HF_?9*x9y04<2FGcJ%A3<=ZKjl)r}I2y98vlB@m5or>o5sf5Z(PSL9TO!d=C@iJM"
    b"><J}Y{%A1OZ}aqN%no-r>k1}=nZZcDVs?e;BAv?OMiPZsrW{QXx8r#i5X6Rdazi`mB7%UY3yrQIzMH{flI$jh-K=w}0dr;4t_+za"
    b"39ljPRSxvYGQr-I&)jE}q`U^Znr#MTBmxenN2|38WqJ-zfyPi=Jq<A(GHL1xC^5<&j)B-};dDCa2s^z^hi|nq(0(D#Lho?%x@-)j"
    b"g@y7831&Lh!o;cxtxQyl4Eq-;_Afnngs`i@su3Ct%Je`nQyh$CbFRKVqs__}3Y0p%)$Q`fBF0`9&@oW06-LGq{e@5}8%xFg0hh~T"
    b"H{107fISrP#KOISfWsRM6vt+xxe}SujqB{9kr`}KH;dd2b1t?MPv|0HkOTq-6ax<l3{x<R3JSv$@a0T~fX9_}lNc<vnAXh#z`0zB"
    b"N@w;&GReY7YH%c3ti}c^Heb{kOhx*ux#5}O#O3PjT48KK-5W#T1SGBo&(^eH*ew`N2e}6}Z8&ZtirR>zUTh~{K#(rBcLNbpgU1{1"
    b"hc7`QJ3Mwn&}EG|RbeY9Xwzh)u8@V3bn^3Fq2KP#MT2>tCgnC|q5*%ejm;K=msZl61B#ZY78O*qt7(YNi$6%P9ab*h$wKlF-^#Jy"
    b"s0rVRyE+sd-)pcx+G#B|7FN)4L5yzdGpalis-BG3k&t#eGAw2r8Dt@<O-jUqIZ={ZjkG2iuE8!Bx}<ckS>{lQiltHtL@AqzXS4BK"
    b"4*G>B7>2AfI2?Mb&Fbm%MWV5MF;yt#%hghCYM?rn8yYK(&3Pk<_6~%`U{YyKM!Pqj>rdwM$^1Ypn}x|ZmdU|KlKEmF7Kvr^!9=>("
    b"7qmFNYNM4a6zgog7I(lM&V;jr`QhoInU(V7!uY~wZDF%CwW{t-bkXEErUFZs5;-aamfL`&H6W=Jk&)hGL*RI4Xp<T`x|>i`1dfX&"
    b"3Q*mW7A&{1gI0gCgMuXS(cMB6iJPxZ`=VI}oo3J|Tvnq?$MhNLQHLV!HK#+4WGa&lds04CK5WQ)HSu1BnAFfGYxc|Af~rop1jQkC"
    b"s<8+ow#7kea&)(=IaC>`jfF;X+yA7;Uesb6lyHmMs>ZcQP>o7_hmF<dk>kzXt$q<bE~H09bUhJeq>?nmE)A7pq2tU9qM3<vi|8%^"
    b"#Vw?pX?PW})4^ky`7D=^Ze`-59;eHwcIf4qT%mtxs8Fp{r{<t2vgK-~T#aP%eX(@1Fce7j2U2;PHz-lUv~E$G?LxUmYwgwAdJT4$"
    b"$?3Ct!>(Y=pBjku4@LW{naX&!GG3Zotj%xK7OoD@tQE$WgV|x7GfL!W5qLh5EJjhJScVeIly#7V2rLUl79#MxRxG;-&4fHhLbi9Y"
    b"er(3plf0w58O><Muv)uV7dxp<C|U<W(2QZiA<%@OaJxvXE{c!<3{nNT>Qt=1EZ3Pk(I}f<0u+R;{IEq7cZezzlM!fbW_~uHEG3Nr"
    b"t0bUAdSplw7lA=slyeC_DcQpz^wPSVbgY%!X{NTDs7Mu)Bt|zV@ZXx{c&8YtCL(m?4mqJ!hHcUiT6BbFKc5`nGkjcJfRFYGm>v!#"
    b"sTB4yvAy&*D+6PpVT@F)orUk^l5KRfO~kUZ$wnqYPsJIi7$=wLWZ}(>E-QziqM&q4qFKZ+Gf5sk)z!ltp13qTvpBtaEms+ZqVR^J"
    b"TASAs&3R+_K(Yw+4p4(oyTTb)B$p`7(D>@EZt=x7BBG1ghGn*60ZAI7i_waqw{+6r5`kr6>Eb37sS!nK?qq<Hw_sTvL_r&#i@<}h"
    b"P?|a!ofI*irEcwFH+M46wctQ!THxF8TmZkdi_?T+oNpxnDWF2lXj&7J)Ye6B@1mj!^p-A0Cy@oL36$1sWx}7xa|B`@mtj{?eL7M="
    b"i+8HK9a_H6X^8a-G9GEpCk<%O?M>&<jpsWX&y%s8d{PI#`2w}QQQXz0A-1d8bRC~!<k9%pCLXed(fp$n*X-mWL6?+-1|_kT-+oSw"
    b"zi1YdT}pB<zbhi^j7hN`9>LG=ax%~!J~Jv2*y%(M8|@Z!JNZNh2WMlGJYuF(%(O6YR&tAnj_9Sd>M$3a)Fv0J)4?X#n0Py%WfO4~"
    b"RDw>x)+#lX$*J^U)gRB`$y7X3+Jqvvps4^RhAKo7IUNKJfZW_kX+}|zL|zM;*4R$E(26^cz@Kly!M+Jum*_@hcN>lkTtL%oK$6e3"
    b";+jyD9~#lHB5<r`G#yFgBS}JF3ep<{rwz}BTDZ_oYVM>pq3Q5ID+btPv|v~*XyB0zTJ&Qxt_ex*z%emoCYr=*>tet!hQM*)dyr(2"
    b"J&;b8M&&wVTU$Gq-QA~dxA&m?Obnk(<*=J$PJYJC>h5U5wzm)v7f}~}Z2A7Lh`)W;^w+<f|K^*E-+Y7k;cwtgtZagg+Gb!N4K$>%"
    b"<AMnJqXcta(AA<NUR2|oWu4~@<W``-LT@y4G5$VF(56hg6+v!?hlO;~5H<$J!NNg?2ZU4$ovdflJ$$^KLGp@;phz|r(LwL>@QF@("
    b"rxMqy#kQ(DFQ_psGUzpAw5^BhG-)g*V_{_66^MY|oNMf8>>#w^n9WGi#n!Hd4kAP&AV6TEyLkvKgTz$=APsFqaO;ij<nt|9s0CPo"
    b"4mdpDT)%8a5}S~eI?kN{HLylL!<Ny|L2g2Wn3Eej$erC{=)C6<_3ydZPHX}SP_zpOLPH0sse^hEK?Dk*QZBR+;qZJbz7<1jKy^2w"
    b"x}m<HF52)ssFw~rzZJvES7&UVpvquEqdQf6NK~vtinUp^E}J3a2m945##}&L_@Uvu@32i58vpWF<i#IbzyH4J+iw*dijhUJ(hz25"
    b"hl<o}rZk!;2py#zN<fakprtok*{!{d7BvN>XSEyXNUM_RP_p7+dfA;CD$YzpnOGPrqumOZ-5m}##z;Y`$tX3QB&HDUOtOQ6wez|y"
    b"OuT~$g@96{E@-gL4kp@0LMt(?Dr}3K*sQ0awM=xnP>SV>OeX7GGx~?d&L3N_4ebP|f^z_GJMlt0@nRbR5NIbbThQdD4)VqN39$)8"
    b"yORpS-i)F^@&mA~UGM+{WCSV&uxe<pbJx@fG6Gr6xY!0}63D`zZ^ePDtUuEUWkrYQA=Tlr1_Ztp%c)mEClfvk9T|QKL_H1Kh%Fd8"
    b"{H#v00KTdjLvJVYP^6wVe7z8eY<a3Q7Re4Wxx#iti`rz<ipgq?JZz=w*ymJ?21ds@JmMm<@dEPvkL^GF*znD_=f3%q&1_O&Flszj"
    b"MQk-v5MpeT6xX2aI_KdwnYx>`<aRx&$<4axq_?vWf76mL==gY_6d9MbM^xA_zs1Mx@-W-ooKAgrhlh{p<&ibSHU|}{BedITXak|u"
    b"Wl^YkWHpa!rsB1jb~%HnBU982hLTEAG8jEnx|GRL&{;~cECPNeo^D07A~4-QHg*1R5%vA~_P;fD{_SEX<Q^yqAOM?&HUdaZ6QI#f"
    b"Z0V%H<%L#4ougL##WO9c7XpF+AcLxdnSuEF@%pV+TwUtVTs<T(+yZKVK4>CsI2Mw`>!b+LR6!fAE_ZMO{iV(+vfe~Mpnxgp(a?(#"
    b"ICck-N8+k5G;uqD3qk~)8buPIX%cuWJ2c^qCKP%T64{2sA(e8${{`6c_DT"
)

ROOM_PIXELS = zlib.decompress(base64.b85decode(ROOM_DATA))

def seeded(seed):
    a = seed & 0xffffffff
    while True:
        a = (a + 0x6d2b79f5) & 0xffffffff; t = a
        t = ((t ^ (t >> 15)) * (t | 1)) & 0xffffffff; t ^= (t + ((t ^ (t >> 7)) * (t | 61))) & 0xffffffff
        yield ((t ^ (t >> 14)) & 0xffffffff) / 4294967296

def scene(width, height, impacts, page, bend):
    w, h = width, height * 2
    rw, rh = ROOM_SIZE
    pix = [[tuple(ROOM_PIXELS[(min(rh-1,y*rh//h)*rw+min(rw-1,x*rw//w))*3:(min(rh-1,y*rh//h)*rw+min(rw-1,x*rw//w))*3+3]) for x in range(w)] for y in range(h)]
    # phone body, bevel and home screen
    ph=max(20,int(h*.78)); pw=max(12,min(int(w*.35),int(ph*.48))); x0=(w-pw)//2; y0=(h-ph)//2
    for y in range(y0, y0+ph):
        for x in range(x0, x0+pw):
            edge=min(x-x0, x0+pw-1-x, y-y0, y0+ph-1-y)
            if edge < max(1,w//200): c=(178,184,189)
            elif edge < max(2,w//100): c=(12,14,17)
            else:
                q=(y-y0)/ph; c=(int(38+18*q),int(71+40*q),int(106+46*q))
                if x < x0+pw*.11 or x > x0+pw*.89: c=(18,24,31)
                if y < y0+ph*.12: c=(22,29,36)
                # simple app grid and dock
                ix=int((x-(x0+pw*.17))/(pw*.17)); iy=int((y-(y0+ph*.28))/(ph*.105))
                if y0+ph*.28 < y < y0+ph*.70 and ix in range(4) and iy in range(4) and (x-(x0+pw*.17))%(pw*.17)<pw*.09:
                    palette=[(72,195,121),(74,154,224),(216,113,100),(223,186,93)]
                    c=palette[(ix+iy+(page*2))%4]
            pix[y][x]=c
    # fracture paths drawn into the display, using the page's seeded crack geometry
    for imp in impacts:
        shape=crack_impact(x0+imp[0]*pw, y0+imp[1]*ph, min(pw,ph), imp[2], seeded(imp[3]).__next__)
        if len(imp)>4 and imp[4]:
            cx,cy=x0+imp[0]*pw,y0+imp[1]*ph; rad=shape['ringR']*.42
            for yy in range(max(y0,int(cy-rad)),min(y0+ph,int(cy+rad)+1)):
                for xx in range(max(x0,int(cx-rad)),min(x0+pw,int(cx+rad)+1)):
                    d=math.hypot(xx-cx,yy-cy)/max(rad,1e-9)
                    if d<1: pix[yy][xx]=(5,7,12) if d<.70 else (38,91,119)
        for line in shape['lines']:
            pts=line['pts']; bright=line['bright']
            for aa,bb in zip(pts,pts[1:]):
                x1,y1=aa; x2,y2=bb; steps=max(1,int(math.hypot(x2-x1,y2-y1)*2))
                for z in range(steps+1):
                    t=z/steps; xx=int(x1+(x2-x1)*t); yy=int(y1+(y2-y1)*t)
                    for oy in range(-1,2):
                        for ox in range(-1,2):
                            if 0<=xx+ox<w and 0<=yy+oy<h:
                                glow=min(1,bright*(.7+bend*.3)); pix[yy+oy][xx+ox]=(int(125+115*glow),int(175+80*glow),int(173+82*glow))
    return pix

def frame_text(pix, width, rows):
    out=[]
    for y in range(rows):
        line=[]
        for x in range(width):
            a,b=pix[2*y][x],pix[2*y+1][x]; lum=(max(a)+max(b))/510
            line.append(RAMP[min(len(RAMP)-1,int(lum*(len(RAMP)-1)+.5))])
        out.append(''.join(line))
    return out

def mouse_hit(mx, my, width, rows):
    ph=max(20,int(rows*2*.78)); pw=max(12,min(int(width*.35),int(ph*.48)))
    x0=(width-pw)//2; y0=(rows*2-ph)//2
    x, y=mx-1, (my-1)*2
    if x0<=x<x0+pw and y0<=y<y0+ph:
        return ((x-x0)/pw,(y-y0)/ph)
    return None

def read_keys(fd, pending):
    fresh=''
    while select.select([fd],[],[],0)[0]:
        chunk=os.read(fd,4096)
        if not chunk: break
        fresh+=chunk.decode(errors='ignore')
    data=pending+fresh; keys=[]; i=0
    while i<len(data):
        if data[i]=='\x1b':
            m=MOUSE_RE.match(data,i)
            if m: keys.append(('mouse',int(m[1]),int(m[2]),int(m[3]),m[4]=='M')); i=m.end(); continue
            m=SS3_RE.match(data,i)
            if m:
                seq=m.group(0)
                if seq=='\x1bOC': keys.append('right')
                elif seq=='\x1bOD': keys.append('left')
                i=m.end(); continue
            m=CSI_RE.match(data,i)
            if m:
                seq=m.group(0)
                if seq in ('\x1b[A','\x1bOA'): keys.append('up')
                elif seq in ('\x1b[B','\x1bOB'): keys.append('down')
                elif seq in ('\x1b[C','\x1bOC'): keys.append('right')
                elif seq in ('\x1b[D','\x1bOD'): keys.append('left')
                i=m.end(); continue
            if data.startswith('\x1b[<',i): i+=3; continue
            if ESC_PREFIX_RE.fullmatch(data[i:]): return keys,data[i:],False
            keys.append('esc'); i+=1; continue
        keys.append(data[i].lower()); i+=1
    return keys,'',False

def parse_args():
    p=argparse.ArgumentParser(); p.add_argument('--at',type=float); p.add_argument('--seed',type=int,default=1); p.add_argument('--selftest',action='store_true'); p.add_argument('--selftest-control',action='store_true'); p.add_argument('--dump-crack',action='store_true'); p.add_argument('--dump',action='store_true'); p.add_argument('--bench',type=int,help=argparse.SUPPRESS)
    p.add_argument('--bleed',choices=['on','off'],default='on'); p.add_argument('--bend',type=float,default=1); p.add_argument('--spread',type=float,default=1)
    return p.parse_args()

def main():
    args=parse_args()
    if args.selftest or args.selftest_control:
        q=crack_impact(500,400,700,1,seeded(71).__next__)
        if args.selftest_control: q['cells'].pop()
        ok=(len(q['cells'])==46 and len(q['lines'])==111 and q['ringR']==82.87724711187184
            and poly_area(q['outline'])==20779.65508323282 and classify_gesture(-120,10,200)=='next'
            and classify_gesture(3,2,120)=='tap' and classify_gesture(30,140,200)=='none')
        print('selftest: crack geometry, seeded draw order, gesture cases '+('PASS' if ok and not args.selftest_control else 'FAIL'))
        return 0 if ok and not args.selftest_control else 1
    if args.dump_crack or args.dump:
        for spread in (.4,1,1.6):
            q=crack_impact(278.3,931.2,860,spread,seeded(123).__next__)
            print(json.dumps({'spread':spread,'cells':q['cells'],'lines':q['lines'],'outline':q['outline'],'ringR':q['ringR']},separators=(',',':')))
        return 0
    width=int(os.environ.get('COLUMNS','80')); height=int(os.environ.get('LINES','24')); rows=height-2
    if width<40 or height<16:
        print('Make the terminal at least 40x16.'); return 0
    impacts=[]
    if args.at is not None: impacts=[(.5,.5,args.spread,args.seed,args.bleed=='on')]
    if args.bench is not None:
        t=time.perf_counter()
        for _ in range(args.bench): scene(width,rows,impacts,0,args.bend)
        print('bench: %.1f fps at %dx%d' % (args.bench/(time.perf_counter()-t),width,height)); return 0
    pix=scene(width,rows,impacts,0,args.bend)
    head=[' cracked screen · %s · %d cracks · bend %.2f · spread %.2f' % ('damaged' if impacts else 'intact',len(impacts),args.bend,args.spread), ' tap/click crack · ←/→ page · M settings · B damage · +/- bend · [/ ] spread · N new screen · Space pause · Q quit']
    if args.at is not None:
        print('\n'.join([s[:width].ljust(width) for s in head]+frame_text(pix,width,rows))); return 0
    fd=sys.stdin.fileno(); old=termios.tcgetattr(fd) if termios and sys.stdin.isatty() else None; pending=''; pending_since=0; paused=False; page=0; suspend=[False]; menu_open=False
    def enter():
        if old: tty.setcbreak(fd)
        sys.stdout.write('\x1b[?1049h\x1b[?25l\x1b[?1000h\x1b[?1006h'); sys.stdout.flush()
    def leave():
        if old: termios.tcsetattr(fd,termios.TCSADRAIN,old)
        sys.stdout.write('\x1b[?1006l\x1b[?1000l\x1b[0m\x1b[?25h\x1b[?1049l'); sys.stdout.flush()
    def on_tstp(signum, frame): suspend[0]=True
    if hasattr(signal,'SIGTSTP'): signal.signal(signal.SIGTSTP,on_tstp)
    for sig in (signal.SIGTERM, signal.SIGHUP): signal.signal(sig, lambda n, _: sys.exit(128 + n))
    enter()
    try:
        while True:
            if suspend[0]:
                suspend[0]=False; leave(); signal.signal(signal.SIGTSTP,signal.SIG_DFL); os.kill(os.getpid(),signal.SIGTSTP); signal.signal(signal.SIGTSTP,on_tstp); enter()
            if old:
                select.select([fd],[],[],1/30)
                keys,pending,esc_ready=read_keys(fd,pending)
            else:
                time.sleep(1/30); keys,esc_ready=[],False
            if pending and not pending_since: pending_since=time.monotonic()
            elif not pending: pending_since=0
            if pending=='\x1b' and (esc_ready or time.monotonic()-pending_since>=ESC_WAIT): keys.append('esc'); pending=''; pending_since=0
            for key in keys:
                    if isinstance(key,tuple):
                        if key[0]=='mouse' and key[4] and key[1]<64 and (key[1]&3)!=3:
                            hit=mouse_hit(key[2],key[3],width,rows)
                            if hit: impacts.append((hit[0],hit[1],args.spread,args.seed+len(impacts),args.bleed=='on'))
                        continue
                    if key=='\x03': raise KeyboardInterrupt
                    if key in ('q','esc'): return 0
                    if key==' ': paused=not paused
                    elif key in ('\r','\n'): impacts.append((.5,.5,args.spread,args.seed+len(impacts),args.bleed=='on'))
                    elif key=='n': impacts=[]
                    elif key=='[': args.spread=max(.4,round((args.spread-.05)*20)/20)
                    elif key==']': args.spread=min(1.6,round((args.spread+.05)*20)/20)
                    elif key=='+': args.bend=min(2,args.bend+.05)
                    elif key=='-': args.bend=max(0,args.bend-.05)
                    elif key=='b': args.bleed='off' if args.bleed=='on' else 'on'
                    elif key=='m': menu_open=not menu_open
                    elif key=='right': page=1
                    elif key=='left': page=0
            width=int(os.get_terminal_size(fd).columns) if old else width; height=int(os.get_terminal_size(fd).lines) if old else height; rows=height-2
            if width<40 or height<16: sys.stdout.write('\x1b[HMake the terminal at least 40x16.'); sys.stdout.flush(); continue
            pix=scene(width,rows,impacts,page,args.bend); lines=head.copy(); lines[0]=' cracked screen · %s · page %d · %d cracks · bend %.2f · spread %.2f' % ('damaged' if impacts else 'intact',page+1,len(impacts),args.bend,args.spread); lines[1]=lines[1]+(' · settings open' if menu_open else '')+(' · paused' if paused else '')
            out=['\x1b[H']
            for s in lines: out.append('\x1b[38;2;205;224;231m\x1b[48;2;12;16;20m'+s[:width].ljust(width)+'\r\n')
            for y in range(rows):
                last=None
                for x in range(width):
                    a,b=pix[y*2][x],pix[y*2+1][x]; c=(*a,*b)
                    if c!=last: out.append('\x1b[38;2;%d;%d;%d;48;2;%d;%d;%dm▀'%c); last=c
                    else: out.append('▀')
                if y<rows-1: out.append('\r\n')
            sys.stdout.write(''.join(out)); sys.stdout.flush()
    except KeyboardInterrupt: return 0
    finally: leave()

if __name__=='__main__': sys.exit(main())
