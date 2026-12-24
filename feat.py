# 相似盤勢用的特徵（歷史與即時共用）
def feats(f,i,D,jd,W,jw):
    m5,m20,m60=f.M[5][i],f.M[20][i],f.M[60][i];dm20,dm60=D.M[20][jd],D.M[60][jd]
    if None in (m5,m20,m60,dm20,dm60) or i<30:return None
    c=f.C[i]
    return [f.SD[i],m5/m20-1,m20/m60-1,c/m60-1,(m20/f.M[20][i-3]-1),c/f.C[i-6]-1,c/f.C[i-30]-1,
            D.SD[jd],c/dm20-1,c/dm60-1,W.SD[jw],(max(f.H[i-30:i+1])/c-1),(1-min(f.L[i-30:i+1])/c)]
