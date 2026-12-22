#!/usr/bin/env python3
"""Portable ITQAN audio mixer. Music is OFF unless explicitly approved."""
import argparse, json, os, subprocess, wave
import numpy as np

SR_DEFAULT = 48000

def decode(path, sr):
    p = subprocess.run(["ffmpeg","-v","error","-i",path,"-ar",str(sr),"-ac","1","-f","f32le","-"],
                       capture_output=True)
    if p.returncode:
        raise RuntimeError(f"Cannot decode audio: {path}: {p.stderr.decode(errors='replace')[-500:]}")
    return np.frombuffer(p.stdout,dtype=np.float32).copy()

def fit(a, n):
    if len(a) >= n: return a[:n].copy()
    return np.pad(a,(0,n-len(a)))

def moving_average(x, width):
    width=max(1,int(width))
    c=np.concatenate(([0.0],np.cumsum(x,dtype=np.float64)))
    y=(c[width:]-c[:-width])/width
    left=width//2
    return np.pad(y,(left,len(x)-len(y)-left),mode="edge") if len(y) else np.zeros_like(x)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--voice",required=True)
    ap.add_argument("--output",required=True)
    ap.add_argument("--duration",type=float,default=None)
    ap.add_argument("--sample-rate",type=int,default=SR_DEFAULT)
    ap.add_argument("--music")
    ap.add_argument("--music-approval")
    ap.add_argument("--sfx-manifest")
    ap.add_argument("--music-level",type=float,default=0.055)
    ap.add_argument("--duck-depth",type=float,default=9.0)
    a=ap.parse_args()
    if not os.path.isfile(a.voice): raise SystemExit(f"Missing voice file: {a.voice}")
    sr=a.sample_rate
    voice=decode(a.voice,sr)
    n=int(round((a.duration if a.duration is not None else len(voice)/sr)*sr))
    if n<=0: raise SystemExit("Duration must be positive")
    voice=fit(voice,n)
    mix=voice.astype(np.float64)
    if a.music:
        if not a.music_approval or not os.path.isfile(a.music_approval):
            raise SystemExit("Music is disabled unless --music-approval points to explicit approval metadata.")
        approval=json.load(open(a.music_approval,encoding="utf-8"))
        if approval.get("approved_by_user") is not True or not approval.get("license") or not approval.get("source"):
            raise SystemExit("Music approval must include approved_by_user=true, source and license.")
        music=fit(decode(a.music,sr),n).astype(np.float64)
        env=moving_average(np.abs(voice),int(sr*0.12))
        env=env/(float(env.max())+1e-9)
        duck=1.0/(1.0+a.duck_depth*env)
        mix += music*a.music_level*duck
    sfx_count=0
    if a.sfx_manifest:
        cues=json.load(open(a.sfx_manifest,encoding="utf-8"))
        if not isinstance(cues,list): raise SystemExit("SFX manifest must be a JSON array.")
        for cue in cues:
            path=cue.get("file","")
            at=float(cue.get("at",-1)); gain=float(cue.get("gain",0.1))
            if not path or not os.path.isfile(path): raise SystemExit(f"Missing SFX file: {path}")
            if at<0 or not 0<=gain<=1: raise SystemExit(f"Invalid SFX cue: {cue}")
            clip=decode(path,sr)
            start=int(round(at*sr))
            if start<n:
                end=min(n,start+len(clip))
                mix[start:end] += clip[:end-start]*gain
                sfx_count+=1
    peak=float(np.max(np.abs(mix))) if len(mix) else 0.0
    if peak>0.98: mix *= 0.98/peak
    os.makedirs(os.path.dirname(os.path.abspath(a.output)),exist_ok=True)
    pcm=(np.clip(mix,-1,1)*32767).astype(np.int16)
    with wave.open(a.output,"wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())
    print(json.dumps({"output":a.output,"duration_s":round(n/sr,3),"sample_rate":sr,
                      "music_used":bool(a.music),"sfx_cues":sfx_count,"peak":round(float(np.max(np.abs(mix))),4)},
                     ensure_ascii=False))

if __name__=="__main__": main()


