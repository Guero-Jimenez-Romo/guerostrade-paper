import unittest
import numpy as np
import pandas as pd
from tecnicos import calcular_tecnicos, resumen_tecnico, ema, suavizar


def datos(cierres):
    return pd.DataFrame({'Close':cierres,'Volume':1000},index=pd.bdate_range('2024-01-01',periods=len(cierres)))


class PruebasTecnicos(unittest.TestCase):
    def test_ema_semilla_y_sin_futuro(self):
        s=pd.Series(range(1,26),dtype=float)
        e=ema(s,20)
        self.assertTrue(e.iloc[:19].isna().all())
        self.assertAlmostEqual(e.iloc[19],10.5)
        self.assertAlmostEqual(e.iloc[20],11.5)
        s.iloc[22:]=9999
        self.assertAlmostEqual(ema(s,20).iloc[21],e.iloc[21])

    def test_rsi_wilder_con_valor_conocido(self):
        cierre=[44.34,44.09,44.15,43.61,44.33,44.83,45.10,45.42,45.84,46.08,45.89,46.03,45.61,46.28,46.28]
        r=calcular_tecnicos(datos(cierre))
        self.assertTrue(r.RSI14.iloc[:14].isna().all())
        self.assertAlmostEqual(r.RSI14.iloc[14],70.4641350211,places=7)
        self.assertAlmostEqual(calcular_tecnicos(datos(np.arange(30)+100.)).RSI14.iloc[-1],100.)
        self.assertAlmostEqual(calcular_tecnicos(datos(200.-np.arange(30))).RSI14.iloc[-1],0.)
        self.assertTrue(calcular_tecnicos(datos([100.]*30)).RSI14.isna().all())

    def test_bollinger_y_macd_inicializacion(self):
        r=calcular_tecnicos(datos(np.arange(1,81,dtype=float)))
        self.assertAlmostEqual(r.BBMedia.iloc[19],10.5)
        self.assertAlmostEqual(r.BBSuperior.iloc[19],10.5+2*np.std(np.arange(1,21),ddof=0))
        self.assertAlmostEqual(r.BBInferior.iloc[19],10.5-2*np.std(np.arange(1,21),ddof=0))
        self.assertEqual(r.MACD.first_valid_index(),r.index[25])
        self.assertEqual(r.MACDReferencia.first_valid_index(),r.index[33])
        self.assertAlmostEqual(r.MACDHistograma.iloc[-1],r.MACD.iloc[-1]-r.MACDReferencia.iloc[-1])

    def test_ajuste_de_rangos_atr_y_estocastico(self):
        d=datos([50.]*30);d['Raw Close']=100.;d['High']=104.;d['Low']=96.
        r=calcular_tecnicos(d)
        self.assertAlmostEqual(r['High Ajustado'].iloc[-1],52.)
        self.assertAlmostEqual(r.ATR14.iloc[-1],4.)
        self.assertEqual(r.ATR14.first_valid_index(),r.index[13])
        self.assertAlmostEqual(r.EstocasticoK.iloc[-1],50.)
        self.assertAlmostEqual(r.EstocasticoD.iloc[-1],50.)
        self.assertEqual(r.EstocasticoD.first_valid_index(),r.index[15])

    def test_rango_verdadero_incluye_salto(self):
        d=datos([50.,55.]);d['Raw Close']=[100.,110.];d['High']=[104.,114.];d['Low']=[96.,106.]
        r=calcular_tecnicos(d)
        self.assertAlmostEqual(r.TR.iloc[0],4.)
        self.assertAlmostEqual(r.TR.iloc[1],7.)

    def test_faltantes_y_rangos_invalidos(self):
        d=datos([100.]*40)
        r=calcular_tecnicos(d)
        self.assertTrue(r.ATR14.isna().all());self.assertTrue(r.EstocasticoK.isna().all())
        self.assertFalse(resumen_tecnico(r)['atr']['disponible'])
        d['Raw Close']=100.;d['High']=99.;d['Low']=101.
        self.assertTrue(calcular_tecnicos(d).ATR14.isna().all())
        d['High']=d['Low']=100.
        r=calcular_tecnicos(d)
        self.assertTrue(r.EstocasticoK.isna().all())
        self.assertAlmostEqual(r.ATR14.iloc[-1],0.)
        s=pd.Series([1.,2.,3.,np.nan,4.,5.,6.])
        w=suavizar(s,3,1/3)
        self.assertTrue(w.iloc[3:6].isna().all());self.assertAlmostEqual(w.iloc[6],5.)
