"""Tests des événements et du traitement des fenêtres incomplètes."""
import numpy as np
from probe_long_life import starts, events, period

def test_signals():
    threat, sleep = np.zeros((2,250),dtype=bool)
    threat[[0,1,29,60,62,105,145,187,190,224]] = True
    sleep[145] = True
    assert starts(threat,sleep) == [0,105,187]

def test_recovery():
    rules = dict(waterComfort=.7, energyComfort=.68)
    t = np.arange(600)
    trace = dict(exposure=(t==20).astype(float), energy=np.full(600,.4),
                 water=np.full(600,.5), sleep=t<0, done=t<0, verb=t==20,
                 water_seen=t<0, fruit_seen=t<0, digestion=.2*(t>=80))
    trace["water"][81:] += .3
    r = events({7:trace},600,rules)
    assert r["episodes"] == 1 and r["run_at_onset"] == 1
    assert r["food"]["restored"] == 1 and r["water"]["restored"] == 0
    trace["exposure"] = t==550
    r = events({7:trace},600,rules)
    assert r["food"]["low"] == 0
    trace["exposure"] = t==210
    trace["done"][250] = True
    r = events({7:{k:v[:251] for k,v in trace.items()}},600,rules)
    assert r["food"]["low"] == r["food"]["died_without_recovery"] == 1

def test_periods():
    rows = [dict(transitions=n, living=1, bites=b, attack_deaths=0, critical=r, stress=0,
                 alarm=0, thirst_critical=0, hunger_critical=0, valence=0)
            for n,b,r in [(100,4,0),(300,5,1)]]
    assert period(rows,0,2)["critical"] == .75
    assert period(rows,1,2)["bites"] == 1
    assert period(rows,2,3) is None

if __name__ == "__main__":
    test_signals()
    test_recovery()
    test_periods()
    print("Long-life checks OK")