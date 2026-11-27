"""Indicadores técnicos descriptivos con inicialización y ajustes explícitos."""
import numpy as np
import pandas as pd


def suavizar(serie, periodos, alpha):
    """Semilla SMA de n observaciones; recursión posterior; reinicia ante nulos."""
    salida = pd.Series(np.nan, index=serie.index, dtype=float)
    semilla = []
    previo = None
    for posicion, valor in enumerate(serie):
        if not np.isfinite(valor):
            semilla = []
            previo = None
            continue
        if previo is None:
            semilla.append(float(valor))
            if len(semilla) == periodos:
                previo = float(np.mean(semilla))
                salida.iloc[posicion] = previo
        else:
            previo = alpha * valor + (1-alpha) * previo
            salida.iloc[posicion] = previo
    return salida


def ema(serie, periodos):
    return suavizar(serie, periodos, 2/(periodos+1))


def calcular_tecnicos(datos):
    datos = datos.copy()
    cierre = datos['Close'].astype(float)
    datos['EMA20'] = ema(cierre,20)
    datos['EMA50'] = ema(cierre,50)
    centro = cierre.rolling(20,min_periods=20).mean()
    dispersion = cierre.rolling(20,min_periods=20).std(ddof=0)
    datos['BBMedia'] = centro
    datos['BBInferior'] = centro - 2*dispersion
    datos['BBSuperior'] = centro + 2*dispersion
    datos['MACD'] = ema(cierre,12)-ema(cierre,26)
    datos['MACDReferencia'] = ema(datos['MACD'],9)
    datos['MACDHistograma'] = datos['MACD']-datos['MACDReferencia']
    cambio = cierre.diff()
    ganancias = suavizar(cambio.clip(lower=0),14,1/14)
    perdidas = suavizar((-cambio).clip(lower=0),14,1/14)
    suma = ganancias + perdidas
    # Sin cambios en toda la ventana: RSI indeterminado, no se inventa un 50.
    datos['RSI14'] = (100*ganancias/suma.where(suma>0)).clip(0,100)

    alto = pd.Series(np.nan,index=datos.index)
    bajo = alto.copy()
    if {'High','Low','Raw Close'}.issubset(datos.columns):
        raw = pd.to_numeric(datos['Raw Close'],errors='coerce')
        factor = cierre / raw.where(raw>0)
        alto = pd.to_numeric(datos['High'],errors='coerce') * factor
        bajo = pd.to_numeric(datos['Low'],errors='coerce') * factor
        # Coherencia por sesión; no mezclar OHLC sin ajustar con cierre ajustado.
        validos = np.isfinite(factor)&np.isfinite(alto)&np.isfinite(bajo)&(factor>0)&(bajo>0)&(alto>=bajo)&(cierre>=bajo-1e-8)&(cierre<=alto+1e-8)
        alto = alto.where(validos)
        bajo = bajo.where(validos)
    apertura = pd.Series(np.nan,index=datos.index)
    if {'Open','Raw Close'}.issubset(datos.columns):
        apertura = pd.to_numeric(datos['Open'],errors='coerce') * (cierre / pd.to_numeric(datos['Raw Close'],errors='coerce').where(lambda x:x>0))
    velas_validas = np.isfinite(apertura)&alto.notna()&bajo.notna()&(apertura>=bajo-1e-8)&(apertura<=alto+1e-8)
    datos['Open Ajustado'] = apertura.where(velas_validas)
    datos['Close Vela'] = cierre.where(velas_validas)
    datos['High Vela'] = alto.where(velas_validas)
    datos['Low Vela'] = bajo.where(velas_validas)
    datos['High Ajustado'] = alto
    datos['Low Ajustado'] = bajo
    minimo = bajo.rolling(14,min_periods=14).min()
    maximo = alto.rolling(14,min_periods=14).max()
    amplitud = maximo-minimo
    datos['EstocasticoK'] = (100*(cierre-minimo)/amplitud.where(amplitud>0)).clip(0,100)
    datos['EstocasticoD'] = datos['EstocasticoK'].rolling(3,min_periods=3).mean()
    previo = cierre.shift()
    tr = pd.concat([alto-bajo,(alto-previo).abs(),(bajo-previo).abs()],axis=1).max(axis=1).where(alto.notna()&bajo.notna())
    datos['TR'] = tr
    datos['ATR14'] = suavizar(tr,14,1/14)
    return datos


def resumen_tecnico(datos):
    definiciones = {
        'ema20':(['EMA20'],'EMA 20'), 'ema50':(['EMA50'],'EMA 50'),
        'bollinger':(['BBInferior','BBMedia','BBSuperior'],'Bollinger'),
        'macd':(['MACD','MACDReferencia','MACDHistograma'],'MACD / referencia / histograma'),
        'rsi':(['RSI14'],'RSI 14'), 'estocastico':(['EstocasticoK','EstocasticoD'],'Estocástico %K / %D'),
        'atr':(['ATR14'],'ATR 14'),
    }
    resultado = {}
    for clave,(columnas,nombre) in definiciones.items():
        disponible = bool(datos[columnas].notna().all(axis=1).any())
        valores = datos[columnas].iloc[-1]
        lectura = ' / '.join(f'{v:.2f}' for v in valores) if valores.notna().all() else 'Sin lectura válida en la última sesión'
        resultado[clave] = {'disponible':disponible,'nombre':nombre,'lectura':lectura,'fecha':datos.index[-1].strftime('%d/%m/%Y')}
    return resultado
