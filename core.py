# 共用：均線、SuperTrend、狀態編碼（歷史統計與即時看板用同一套）
def ma(C,n):
    out=[None]*len(C);s=0
    for i,c in enumerate(C):
        s+=c
        if i>=n:s-=C[i-n]
        if i>=n-1:out[i]=s/n
    return out
def supertrend(H,L,C,p=14,m=3):
    n=len(C);tr=[H[0]-L[0]]+[max(H[i]-L[i],abs(H[i]-C[i-1]),abs(L[i]-C[i-1])) for i in range(1,n)]
    atr=[None]*n;atr[p-1]=sum(tr[:p])/p
    for i in range(p,n):atr[i]=(atr[i-1]*(p-1)+tr[i])/p
    up=dn=None;d=1;dirs=[0]*n;line=[None]*n
    for i in range(p-1,n):
        hl=(H[i]+L[i])/2;bu=hl+m*atr[i];bl=hl-m*atr[i]
        if up is None:up,dn=bu,bl;continue
        up=bu if (bu<up or C[i-1]>up) else up;dn=bl if (bl>dn or C[i-1]<dn) else dn
        if d==1 and C[i]<dn:d=-1
        elif d==-1 and C[i]>up:d=1
        dirs[i]=d;line[i]=dn if d==1 else up
    return dirs,line
def state(C,M,SD,i):
    """回傳狀態字串：ST方向｜均線排列｜MA20斜率｜糾結"""
    m5,m10,m20,m60=(M[p][i] for p in (5,10,20,60))
    if None in (m5,m10,m20,m60) or i<5:return None
    if m5>m20>m60:al='多頭排列'
    elif m5<m20<m60:al='空頭排列'
    elif C[i]>m60:al='60上方交錯'
    else:al='60下方交錯'
    sl='MA20上彎' if m20>M[20][i-3] else 'MA20下彎'
    spread=(max(m5,m10,m20)-min(m5,m10,m20))/C[i]
    return f"{'ST多' if SD[i]>0 else 'ST空'}｜{al}｜{sl}",spread
