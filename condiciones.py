"""Evaluación técnica compartida sobre velas cerradas de un minuto."""

import math

import pandas as pd

from tecnicos import calcular_tecnicos

MAX_EDAD = 180


def evaluar_condiciones(rsi, macd_previo, referencia_previa, macd, referencia,
                       cierre, banda_inferior, banda_superior, volumen, volumen_medio):
    def comparar(funcion, *valores):
        if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in valores):
            return None
        return bool(funcion(*valores))
    compra = {'RSI < 30': comparar(lambda x:x<30,rsi),
              'MACD cruza arriba': comparar(lambda a,b,c,d:a<=b and c>d,macd_previo,referencia_previa,macd,referencia),
              'Cierre bajo banda inferior': comparar(lambda a,b:a<b,cierre,banda_inferior),
              'Volumen bajo promedio': comparar(lambda a,b:a<b,volumen,volumen_medio)}
    venta = {'RSI > 70': comparar(lambda x:x>70,rsi),
             'MACD cruza abajo': comparar(lambda a,b,c,d:a>=b and c<d,macd_previo,referencia_previa,macd,referencia),
             'Cierre sobre banda superior': comparar(lambda a,b:a>b,cierre,banda_superior),
             'Volumen sobre promedio': comparar(lambda a,b:a>b,volumen,volumen_medio)}
    if any(v is None for v in compra.values()):señal='SIN DATOS'
    elif all(compra.values()):señal='COMPRA'
    elif all(venta.values()):señal='VENTA'
    else:señal='SIN SEÑAL'
    return {'senal': señal, 'compra': compra, 'venta': venta}


def analizar_velas(barras, ahora, conectado, mercado_abierto, origen="yahoo_1m"):
    if not conectado:
        return {'estado': 'desconectado', 'senal': 'SIN DATOS'}
    if not mercado_abierto:
        return {'estado': 'mercado cerrado', 'senal': 'SIN DATOS'}
    completas = sorted((int(t), b) for t, b in barras.items()
                       if b.get('origen') == origen and int(t)+60 <= ahora)
    if not completas:
        return {'estado': 'sin datos', 'senal': 'SIN DATOS'}
    ultimo = completas[-1][0]
    # La edad se mide desde el cierre de la vela, no desde su apertura.
    edad = max(0, int(ahora - (ultimo+60)))
    base = {'vela': ultimo, 'edad': edad}
    if edad > MAX_EDAD:
        return {**base, 'estado': 'atrasado', 'senal': 'SIN DATOS'}
    # Al no reconstruir huecos se necesitan 50 minutos reales consecutivos.
    if len(completas) < 50 or any(completas[-i][0] - completas[-i-1][0] != 60 for i in range(1, 50)):
        return {**base, 'estado': 'historial incompleto', 'senal': 'SIN DATOS'}
    # No unir datos de una muestra parcial intercalada ni evaluar una vela antigua
    # si existe una vela cerrada más reciente aún no reconciliada por Yahoo.
    if any(int(t)>ultimo and int(t)+60<=ahora for t in barras):
        return {**base, 'estado': 'esperando vela completa', 'senal': 'SIN DATOS'}
    filas = []
    for t, b in completas:
        try:
            o,h,l,c = (float(b[k]) for k in ('open','high','low','close'))
            vol = float(b['volume']) if b.get('volume') is not None else float('nan')
            if not all(math.isfinite(v) and v>0 for v in (o,h,l,c)) or h<max(o,c,l) or l>min(o,c,h):
                return {**base, 'estado': 'datos inválidos', 'senal': 'SIN DATOS'}
            if math.isfinite(vol) and vol<0:return {**base, 'estado': 'datos inválidos', 'senal': 'SIN DATOS'}
            filas.append((t,o,h,l,c,vol))
        except (KeyError, TypeError, ValueError, OverflowError):
            return {**base, 'estado': 'datos inválidos', 'senal': 'SIN DATOS'}
    df=pd.DataFrame(filas, columns=['t','Open','High','Low','Close','Volume']).set_index('t')
    df['Raw Close']=df['Close']
    df=calcular_tecnicos(df)
    anterior=df.iloc[-2]; actual=df.iloc[-1]
    # Exigir los 20 volúmenes anteriores, sin incluir el minuto evaluado.
    promedio=df.Volume.iloc[-21:-1].mean() if df.Volume.iloc[-21:-1].notna().all() else float('nan')
    calculo=evaluar_condiciones(float(actual.RSI14),float(anterior.MACD),float(anterior.MACDReferencia),
                                float(actual.MACD),float(actual.MACDReferencia),float(actual.Close),
                                float(actual.BBInferior),float(actual.BBSuperior),float(actual.Volume),float(promedio))
    def seguro(v):
        valor=float(v)
        return valor if math.isfinite(valor) else None
    return {**base,'estado':'datos parciales' if calculo['senal']=='SIN DATOS' else 'observando',**calculo,'valores':{
        'rsi':seguro(actual.RSI14),'macd':seguro(actual.MACD),'referencia':seguro(actual.MACDReferencia),
        'cierre':seguro(actual.Close),'banda_inferior':seguro(actual.BBInferior),
        'banda_superior':seguro(actual.BBSuperior),'volumen':seguro(actual.Volume),'volumen_medio':seguro(promedio)}}
