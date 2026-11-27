"""Conversión de velas cerradas de la API pública de MEXC Spot."""

import math


def convertir_spot(data,ahora):
    barras={}
    for x in data:
        if len(x)<7:continue
        try:
            t=int(x[0])//1000
            if t%60 or t+60>ahora:continue
            o,h,l,c,v=map(float,x[1:6])
            if not all(math.isfinite(q) for q in [o,h,l,c,v]) or min(o,h,l,c)<=0 or v<0 or h<max(o,c,l) or l>min(o,c,h):continue
            barras[t]=dict(open=o,high=h,low=l,close=c,volume=v,origen='mexc_1m')
        except (ValueError,TypeError,OverflowError):continue
    return barras
