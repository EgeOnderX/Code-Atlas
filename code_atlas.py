#!/usr/bin/env python3
"""Code Atlas - dependency-free local code explorer powered by Ollama."""
from __future__ import annotations

import argparse
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

APP_NAME = "Code Atlas"
OLLAMA_URL = "http://localhost:11434"
MAX_FILE_BYTES = 2 * 1024 * 1024
SMALL_FILE_BYTES = 48 * 1024
MAX_FILES = 2500
IGNORED_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "__pycache__", ".venv", "venv",
    "env", "build", "dist", "target", "vendor", "coverage", ".idea", ".vscode",
    ".next", ".nuxt", ".pytest_cache", ".mypy_cache", ".ruff_cache", "site-packages",
}
IGNORED_SUFFIXES = {".pyc", ".pyo", ".so", ".dll", ".exe", ".bin", ".o", ".a", ".class", ".jar", ".lock"}
SOURCE_EXTENSIONS = {
    ".py", ".pyi", ".c", ".h", ".cc", ".cpp", ".hpp", ".asm", ".s", ".S",
    ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".html", ".htm", ".css",
    ".scss", ".java", ".cs", ".go", ".rs", ".rb", ".php", ".swift", ".kt",
    ".kts", ".sh", ".bash", ".sql", ".lua", ".toml", ".yaml", ".yml", ".xml",
    ".json", ".md", ".vue", ".svelte", ".dart", ".r", ".R", ".pl", ".ps1",
}

HTML = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Code Atlas</title>
<style>
:root{color-scheme:dark;--bg:#0b1020;--panel:#111a2e;--panel2:#17223a;--line:#263653;--text:#e8eefb;--muted:#91a1bd;--accent:#72a7ff;--green:#58d6a0;--orange:#ffbd69;--red:#ff7777}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:14px/1.5 Inter,ui-sans-serif,system-ui,-apple-system,Segoe UI,sans-serif}button,input,select{font:inherit}button{cursor:pointer;border:1px solid var(--line);background:#1a2944;color:var(--text);padding:9px 13px;border-radius:8px}button:hover{border-color:var(--accent);background:#203556}button.primary{background:#2862b8;border-color:#397bdc}button:disabled{opacity:.45;cursor:not-allowed}input,select{background:#0c1528;color:var(--text);border:1px solid var(--line);border-radius:8px;padding:9px;min-width:0}input:focus,select:focus{outline:1px solid var(--accent);border-color:var(--accent)}
header{height:64px;border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;padding:0 20px;background:#0e172a;gap:14px}header .brand{font-weight:750;font-size:18px;letter-spacing:.2px}header .brand span{color:var(--accent)}.status{color:var(--muted);font-size:12px}.toolbar{display:flex;align-items:center;gap:8px;flex-wrap:wrap;padding:12px 16px;border-bottom:1px solid var(--line);background:#0d1628}.toolbar input#project{flex:1;min-width:240px}.toolbar select{width:190px}.layout{display:grid;grid-template-columns:minmax(0,1fr) 370px;height:calc(100vh - 126px);min-height:500px}.workspace{position:relative;min-width:0;overflow:hidden;background:radial-gradient(circle at 50% 50%,#14213a 0,#0b1020 72%)}#map{width:100%;height:100%;display:block;cursor:grab}#map:active{cursor:grabbing}.map-hud{position:absolute;left:14px;top:14px;display:flex;gap:8px;flex-wrap:wrap;pointer-events:none}.pill{background:#111c31dd;border:1px solid var(--line);padding:5px 9px;border-radius:20px;color:var(--muted);font-size:12px}.map-tools{position:absolute;right:14px;top:14px;display:flex;gap:6px}.map-tools button{padding:6px 10px;background:#111c31dd}.empty{position:absolute;inset:0;display:grid;place-content:center;text-align:center;color:var(--muted);pointer-events:none}.empty strong{font-size:19px;color:var(--text);margin-bottom:6px}.sidebar{background:var(--panel);border-left:1px solid var(--line);overflow:auto;padding:16px}.section{border-bottom:1px solid var(--line);padding-bottom:15px;margin-bottom:15px}.section:last-child{border:0}.section h2{font-size:13px;text-transform:uppercase;letter-spacing:1px;color:var(--muted);margin:0 0 10px}.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:7px}.stat{background:var(--panel2);padding:9px;border-radius:8px}.stat b{display:block;font-size:18px}.stat span{color:var(--muted);font-size:11px}.file-title{font-size:16px;font-weight:700;overflow-wrap:anywhere}.meta{font-size:12px;color:var(--muted);margin-top:3px}.summary{white-space:pre-wrap;overflow-wrap:anywhere;color:#dce6f7}.placeholder{color:var(--muted);font-size:13px}.file-list{display:flex;flex-direction:column;gap:5px;max-height:210px;overflow:auto}.file-item{display:flex;justify-content:space-between;gap:8px;text-align:left;padding:7px 9px;background:#0e182b;border-radius:7px;border:1px solid transparent}.file-item.active{border-color:var(--accent);background:#172b49}.file-item span:first-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.file-item small{color:var(--muted);white-space:nowrap}.log{height:120px;overflow:auto;background:#091120;border:1px solid var(--line);border-radius:8px;padding:8px;font:11px/1.5 ui-monospace,monospace;color:#a9bad5;white-space:pre-wrap}.progress{height:4px;background:#23324c;border-radius:5px;overflow:hidden;margin-top:8px}.progress>i{display:block;height:100%;width:0;background:var(--accent);transition:width .2s}.field{display:flex;gap:7px}.field input{flex:1}.warning{color:var(--orange)}.error{color:var(--red)}.muted{color:var(--muted)}.side-actions{display:flex;gap:8px;flex-wrap:wrap}.side-actions a{text-decoration:none;display:inline-flex;align-items:center;justify-content:center;border:1px solid var(--line);background:#1a2944;color:var(--text);padding:9px 13px;border-radius:8px}.side-actions a:hover{border-color:var(--accent);background:#203556}.about-overlay{position:fixed;inset:0;background:#050914cc;display:none;align-items:center;justify-content:center;padding:20px;z-index:20}.about-overlay.open{display:flex}.about-card{width:min(480px,100%);background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:22px;box-shadow:0 20px 70px #0009}.about-head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:12px}.about-head h2{margin:0;font-size:18px}.about-card p{color:#c4d0e5}.about-card a{color:var(--accent)}
@media(max-width:900px){.layout{grid-template-columns:1fr;height:auto}.workspace{height:58vh;min-height:400px}.sidebar{border-left:0;border-top:1px solid var(--line)}header{padding:0 12px}.toolbar{padding:9px}.toolbar input#project{min-width:100%}}
</style></head>
<body>
<header><div><div class="brand">◈ <span>CODE</span> ATLAS</div><div class="status">Local source explorer · Ollama-powered analysis</div></div><div class="status" id="connection">Checking Ollama…</div></header>
<div class="toolbar"><input id="project" placeholder="Project folder path (e.g. /home/user/project, ~/Desktop/project, or file:///home/user/project)"><button class="primary" id="scanBtn">Scan project</button><input id="search" placeholder="Search files…" style="max-width:210px"><select id="model"><option value="">Loading models…</option></select><button id="analyzeBtn" disabled>Analyze selected</button></div>
<div class="layout"><main class="workspace"><canvas id="map"></canvas><div class="map-hud"><span class="pill" id="nodeCount">0 files</span><span class="pill" id="edgeCount">0 links</span><span class="pill">Scroll to zoom · Drag to pan</span></div><div class="map-tools"><button id="fitBtn">Fit</button><button id="resetBtn">Reset</button></div><div class="empty" id="empty"><strong>Explore a codebase</strong><span>Enter a local project path and scan to build its dependency map.</span></div></main>
<aside class="sidebar"><div class="section"><h2>Project overview</h2><div class="stats"><div class="stat"><b id="statFiles">0</b><span>Source files</span></div><div class="stat"><b id="statLines">0</b><span>Lines</span></div><div class="stat"><b id="statBytes">0 B</b><span>Total size</span></div></div></div>
<div class="section"><h2>Selected file</h2><div id="selected"><div class="placeholder">Select a node in the map or a file in the list.</div></div></div>
<div class="section"><h2>File index</h2><div class="file-list" id="fileList"><div class="placeholder">No project scanned yet.</div></div></div>
<div class="section"><h2>Activity</h2><div class="log" id="log">Ready. Ollama endpoint: http://localhost:11434</div><div class="progress"><i id="progress"></i></div></div>
<div class="section"><h2>Project</h2><div class="side-actions"><a href="https://github.com/EgeOnderX" target="_blank" rel="noopener noreferrer">GitHub</a><button id="aboutBtn" type="button">About</button></div></div></aside></div>
<div class="about-overlay" id="aboutOverlay" role="dialog" aria-modal="true" aria-labelledby="aboutTitle"><div class="about-card"><div class="about-head"><h2 id="aboutTitle">About Code Atlas</h2><button id="closeAbout" type="button" aria-label="Close">Close</button></div><p>Code Atlas is a local source-code explorer with dependency visualization and Ollama-powered analysis.</p><p><strong>License:</strong> Apache License 2.0.</p><p>Static analysis runs locally. Only the selected file's analysis context is sent to your local Ollama instance. No cloud service is used.</p><p><a href="https://github.com/EgeOnderX" target="_blank" rel="noopener noreferrer">GitHub profile</a></p></div></div>
<script>
const $=id=>document.getElementById(id);const canvas=$('map'),ctx=canvas.getContext('2d');let files=[],edges=[],nodes=[],selected=null,scale=1,offset={x:0,y:0},drag=null,animation=0,analysisText='',busy=false;
function log(s){const el=$('log');el.textContent+=`\n${s}`;el.scrollTop=el.scrollHeight}
function fmt(n){if(n<1024)return n+' B';if(n<1048576)return (n/1024).toFixed(1)+' KB';return (n/1048576).toFixed(1)+' MB'}
async function api(path,opts={}){const r=await fetch(path,opts);if(!r.ok){let t=await r.text();throw new Error(t||`HTTP ${r.status}`)}return r}
async function loadModels(){try{const data=await (await api('/api/models')).json();$('model').innerHTML='';for(const m of data.models||[]){let o=document.createElement('option');o.value=m.name;o.textContent=m.name;$('model').append(o)}if(!data.models?.length){$('model').innerHTML='<option value="">No models found</option>';$('connection').textContent='Ollama online · no models';}else $('connection').textContent='Ollama connected · '+data.models.length+' model(s)';}catch(e){$('connection').textContent='Ollama unavailable';$('connection').className='status error';$('model').innerHTML='<option value="">Ollama unavailable</option>';log('Ollama: '+e.message)}}
function makeNodes(){const columns=Math.max(1,Math.ceil(Math.sqrt(files.length*(canvas.clientWidth/Math.max(1,canvas.clientHeight)))));const gapX=190,gapY=155;nodes=files.map((f,i)=>({id:f.path,x:(i%columns)*gapX,y:Math.floor(i/columns)*gapY,vx:0,vy:0,r:Math.max(7,Math.min(23,7+Math.sqrt(f.size)/22+Math.sqrt(f.symbols.length)*1.2)),f,i}));const by=new Map(nodes.map(n=>[n.id,n]));edges=files.flatMap(f=>f.dependencies.filter(d=>by.has(d)).map(d=>({a:f.path,b:d})));$('nodeCount').textContent=files.length+' files';$('edgeCount').textContent=edges.length+' links';$('statFiles').textContent=files.length;$('statLines').textContent=files.reduce((a,f)=>a+f.lines,0).toLocaleString();$('statBytes').textContent=fmt(files.reduce((a,f)=>a+f.size,0));$('empty').style.display=files.length?'none':'grid';renderList();fit();}
function renderList(){let q=$('search').value.toLowerCase();let list=$('fileList');list.innerHTML='';let found=files.filter(f=>f.path.toLowerCase().includes(q));for(let f of found.slice(0,500)){let b=document.createElement('button');b.className='file-item'+(selected===f.path?' active':'');let a=document.createElement('span');a.textContent=f.path;let z=document.createElement('small');z.textContent=f.lines+' lines';b.append(a,z);b.onclick=()=>select(f.path);list.append(b)}if(!found.length)list.innerHTML='<div class="placeholder">No matching files.</div>';}
function select(path){selected=path;const f=files.find(x=>x.path===path);if(!f)return;const box=$('selected');box.innerHTML='';let title=document.createElement('div');title.className='file-title';title.textContent=f.path;let meta=document.createElement('div');meta.className='meta';meta.textContent=`${f.lines.toLocaleString()} lines · ${fmt(f.size)} · ${f.extension||'no extension'}`;let symbols=document.createElement('div');symbols.className='summary';symbols.style.marginTop='9px';symbols.textContent='Symbols: '+(f.symbols.length?f.symbols.join(', '):'No symbols detected');let deps=document.createElement('div');deps.className='summary';deps.style.marginTop='8px';deps.textContent='Resolved links: '+(f.dependencies.length?f.dependencies.join(', '):'No internal dependency links');let result=document.createElement('div');result.id='analysisResult';result.className='summary';result.style.marginTop='12px';result.textContent=f.analysis||'Not analyzed yet.';box.append(title,meta,symbols,deps,result);$('analyzeBtn').disabled=busy||!$('model').value;renderList();draw();}
function resize(){const dpr=devicePixelRatio||1;canvas.width=canvas.clientWidth*dpr;canvas.height=canvas.clientHeight*dpr;ctx.setTransform(dpr,0,0,dpr,0,0);draw()}window.addEventListener('resize',resize);
function fit(){if(!nodes.length){draw();return}let minX=Math.min(...nodes.map(n=>n.x)),maxX=Math.max(...nodes.map(n=>n.x)),minY=Math.min(...nodes.map(n=>n.y)),maxY=Math.max(...nodes.map(n=>n.y));let w=Math.max(1,maxX-minX),h=Math.max(1,maxY-minY);scale=Math.min((canvas.clientWidth-100)/w,(canvas.clientHeight-100)/h,1.5);offset.x=canvas.clientWidth/2-(minX+maxX)/2*scale;offset.y=canvas.clientHeight/2-(minY+maxY)/2*scale;draw()}
function draw(){const w=canvas.clientWidth,h=canvas.clientHeight;ctx.clearRect(0,0,w,h);if(!nodes.length)return;let active=new Set([selected]);for(let e of edges){if(e.a===selected)active.add(e.b);if(e.b===selected)active.add(e.a)}for(let e of edges){let a=nodes.find(n=>n.id===e.a),b=nodes.find(n=>n.id===e.b);if(!a||!b)continue;let hi=active.has(a.id)&&active.has(b.id);ctx.beginPath();ctx.moveTo(a.x*scale+offset.x,a.y*scale+offset.y);ctx.lineTo(b.x*scale+offset.x,b.y*scale+offset.y);ctx.strokeStyle=hi?'#72a7ff':'#293957';ctx.globalAlpha=hi?.95:.42;ctx.lineWidth=hi?1.8:1;ctx.stroke()}ctx.globalAlpha=1;for(let n of nodes){let x=n.x*scale+offset.x,y=n.y*scale+offset.y;let hi=active.has(n.id),is=n.id===selected;ctx.beginPath();ctx.arc(x,y,n.r*scale,0,Math.PI*2);ctx.fillStyle=is?'#72a7ff':hi?'#3d8b91':'#30415f';ctx.fill();ctx.strokeStyle=is?'#d7e7ff':'#6681aa';ctx.lineWidth=is?2.5:1;ctx.stroke();if(scale>.48){ctx.font=`${Math.max(9,Math.min(13,11*scale))}px system-ui`;ctx.textAlign='center';ctx.fillStyle=hi?'#f2f6ff':'#a9bad5';ctx.fillText(n.f.path.split('/').pop(),x,y+n.r*scale+14)}}}
// The dependency map is intentionally static: nodes move only when the user drags them.
function pos(e){let r=canvas.getBoundingClientRect();return{x:e.clientX-r.left,y:e.clientY-r.top}}
canvas.addEventListener('pointerdown',e=>{let p=pos(e),hit=null;for(let n of nodes){let x=n.x*scale+offset.x,y=n.y*scale+offset.y;if(Math.hypot(p.x-x,p.y-y)<Math.max(10,n.r*scale+3)){hit=n;break}}drag={x:p.x,y:p.y,ox:offset.x,oy:offset.y,node:hit};canvas.setPointerCapture(e.pointerId)});
canvas.addEventListener('pointermove',e=>{if(!drag)return;let p=pos(e);if(drag.node){drag.node.x=(p.x-offset.x)/scale;drag.node.y=(p.y-offset.y)/scale;drag.node.vx=drag.node.vy=0;draw()}else{offset.x=drag.ox+p.x-drag.x;offset.y=drag.oy+p.y-drag.y;draw()}});
canvas.addEventListener('pointerup',()=>{if(drag?.node)select(drag.node.id);drag=null});canvas.addEventListener('wheel',e=>{e.preventDefault();let p=pos(e),old=scale;scale=Math.max(.15,Math.min(3,scale*(e.deltaY<0?1.1:.9)));offset.x=p.x-(p.x-offset.x)*scale/old;offset.y=p.y-(p.y-offset.y)*scale/old;draw()},{passive:false});
$('scanBtn').onclick=async()=>{let path=$('project').value.trim();if(!path){log('Enter a project folder path first.');return} $('scanBtn').disabled=true;log('Scanning '+path+' …');try{let data=await (await api('/api/scan',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({path})})).json();files=data.files;selected=null;makeNodes();$('selected').innerHTML='<div class="placeholder">Select a node to inspect its structure.</div>';log(`Scan complete: ${files.length} files, ${data.edges} internal links. ${data.skipped} files skipped.`)}catch(e){log('Scan failed: '+e.message)}finally{$('scanBtn').disabled=false}};
$('search').oninput=()=>{renderList();let q=$('search').value.toLowerCase();let f=files.find(x=>x.path.toLowerCase().includes(q));if(q&&f)select(f.path)};$('fitBtn').onclick=fit;$('resetBtn').onclick=()=>{scale=1;offset={x:0,y:0};fit()};$('model').onchange=()=>{$('analyzeBtn').disabled=busy||!selected||!$('model').value};
$('analyzeBtn').onclick=async()=>{if(!selected||busy)return;let f=files.find(x=>x.path===selected),model=$('model').value;if(!f||!model)return;busy=true;$('analyzeBtn').disabled=true;analysisText='';f.analysis='';select(selected);log(`Analyzing ${f.path} with ${model} …`);const out=$('analysisResult');out.textContent='';try{const r=await api('/api/analyze',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({path:$('project').value.trim(),file:f.path,model})});const reader=r.body.getReader(),decoder=new TextDecoder();let buffer='';while(true){const {value,done}=await reader.read();if(done)break;buffer+=decoder.decode(value,{stream:true});let parts=buffer.split('\n\n');buffer=parts.pop();for(let p of parts){if(!p.startsWith('data:'))continue;let raw=p.slice(5).trim();if(!raw)continue;let msg=JSON.parse(raw);if(msg.token){analysisText+=msg.token;out.textContent=analysisText;out.scrollIntoView({block:'nearest'})}if(msg.error)throw new Error(msg.error);if(msg.done){f.analysis=analysisText}}}f.analysis=analysisText;log('Analysis completed: '+f.path)}catch(e){out.textContent='Analysis error: '+e.message;log('Analysis failed: '+e.message)}finally{busy=false;$('analyzeBtn').disabled=!selected||!$('model').value}};
$('aboutBtn').onclick=()=>$('aboutOverlay').classList.add('open');$('closeAbout').onclick=()=>$('aboutOverlay').classList.remove('open');$('aboutOverlay').onclick=e=>{if(e.target===$('aboutOverlay'))$('aboutOverlay').classList.remove('open')};window.addEventListener('keydown',e=>{if(e.key==='Escape')$('aboutOverlay').classList.remove('open')});
loadModels();resize();draw();
</script></body></html>'''


def is_ignored_dir(name: str) -> bool:
    return name.lower() in IGNORED_DIRS or name.startswith(".") and name not in {".github"}


def normalize_project_path(raw: str) -> Path:
    """Accept native paths and local file:// URLs from desktop/browser interfaces."""
    value = raw.strip()
    parsed = urlparse(value)
    if parsed.scheme.lower() == "file":
        if parsed.netloc not in ("", "localhost"):
            raise ValueError("Only local file:// paths are supported.")
        value = unquote(parsed.path)
    elif re.search(r"%[0-9a-fA-F]{2}", value):
        # Also accept URL-encoded local paths such as /home/user/Masa%C3%BCst%C3%BC.
        value = unquote(value)
    return Path(os.path.expandvars(os.path.expanduser(value))).resolve()


def read_text(path: Path) -> str:
    raw = path.read_bytes()
    if b"\x00" in raw[:4096]:
        raise ValueError("binary file")
    return raw.decode("utf-8", errors="replace")


def extract_symbols(text: str, ext: str) -> list[str]:
    patterns = []
    if ext in {".py", ".pyi"}:
        patterns = [r"^\s*(?:async\s+)?def\s+([A-Za-z_]\w*)\s*\(", r"^\s*class\s+([A-Za-z_]\w*)\b"]
    elif ext in {".c", ".h", ".cc", ".cpp", ".hpp", ".java", ".cs", ".go", ".rs", ".js", ".jsx", ".ts", ".tsx", ".php", ".swift", ".kt", ".kts", ".dart"}:
        patterns = [r"^\s*(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\(", r"^\s*(?:export\s+)?class\s+([A-Za-z_$][\w$]*)\b", r"^\s*(?:public|private|protected|static|inline|extern|virtual|const|unsigned|void|int|char|float|double|bool|auto|fn|func|def)\b[^;{}]*?\b([A-Za-z_]\w*)\s*\([^;{}]*\)\s*(?:\{|;|$)"]
    elif ext in {".html", ".htm", ".vue", ".svelte", ".xml"}:
        patterns = [r"<([A-Za-z][\w:-]*)\b"]
    elif ext in {".asm", ".s", ".S"}:
        patterns = [r"^\s*([A-Za-z_.$][\w.$]*):"]
    found = []
    for line in text.splitlines():
        for pattern in patterns:
            m = re.search(pattern, line)
            if m:
                name = m.group(1)
                if name not in found:
                    found.append(name)
                break
    return found[:300]


def extract_imports(text: str, ext: str) -> list[str]:
    found = []
    patterns = {
        ".py": [r"^\s*import\s+([\w.]+)", r"^\s*from\s+([\w.]+)\s+import\s+"],
        ".pyi": [r"^\s*import\s+([\w.]+)", r"^\s*from\s+([\w.]+)\s+import\s+"],
        ".c": [r'^\s*#\s*include\s*[<"]([^>"]+)[>"]'], ".h": [r'^\s*#\s*include\s*[<"]([^>"]+)[>"]'],
        ".cc": [r'^\s*#\s*include\s*[<"]([^>"]+)[>"]'], ".cpp": [r'^\s*#\s*include\s*[<"]([^>"]+)[>"]'], ".hpp": [r'^\s*#\s*include\s*[<"]([^>"]+)[>"]'],
        ".js": [r"(?:import\s+(?:.*?\s+from\s+)?|require\s*\()\s*['\"]([^'\"]+)"],
        ".jsx": [r"(?:import\s+(?:.*?\s+from\s+)?|require\s*\()\s*['\"]([^'\"]+)"],
        ".mjs": [r"(?:import\s+(?:.*?\s+from\s+)?|require\s*\()\s*['\"]([^'\"]+)"],
        ".cjs": [r"(?:import\s+(?:.*?\s+from\s+)?|require\s*\()\s*['\"]([^'\"]+)"],
        ".ts": [r"(?:import\s+(?:.*?\s+from\s+)?|require\s*\()\s*['\"]([^'\"]+)"],
        ".tsx": [r"(?:import\s+(?:.*?\s+from\s+)?|require\s*\()\s*['\"]([^'\"]+)"],
        ".go": [r'"([^"\n]+)"'], ".rs": [r"^\s*use\s+([\w:]+)"],
        ".java": [r"^\s*import\s+([\w.*]+);"], ".cs": [r"^\s*using\s+([\w.]+);"],
        ".php": [r"(?:require|include)(?:_once)?\s*\(?\s*['\"]([^'\"]+)"],
    }
    for pattern in patterns.get(ext, []):
        for m in re.finditer(pattern, text, re.MULTILINE):
            item = m.group(1).strip()
            if item and item not in found:
                found.append(item)
    return found[:300]


def resolve_dependencies(file_rel: str, imports: list[str], known: set[str]) -> list[str]:
    base = Path(file_rel).parent
    result = []
    for item in imports:
        candidates = []
        raw = item.replace("\\", "/")
        if raw.startswith("."):
            target = (base / raw)
            candidates.append(target.as_posix())
            for ext in SOURCE_EXTENSIONS:
                candidates.append((Path(str(target) + ext)).as_posix())
                candidates.append((target / ("index" + ext)).as_posix())
        else:
            dotted = raw.replace(".", "/")
            candidates.append(dotted)
            for ext in SOURCE_EXTENSIONS:
                candidates.extend([dotted + ext, dotted + "/__init__" + ext])
        for candidate in candidates:
            normalized = Path(candidate).as_posix().lstrip("./")
            if normalized in known and normalized != file_rel:
                if normalized not in result:
                    result.append(normalized)
                break
    return result


def make_prompt(file_info: dict, content: str) -> str:
    return f"""You are a senior software engineer performing a precise source-file review. Analyze only the supplied evidence. Do not invent behavior or claim that code exists when it is not shown. Clearly mark uncertainty. Keep the response concise and use exactly these four headings in English:\n\n1. One-sentence summary: The file's primary responsibility.\n2. Inputs / Outputs / State: Inputs it accepts, outputs it produces, and state it reads or changes.\n3. Connections: Modules, files, APIs, or external interfaces it interacts with. Distinguish resolved internal links from unresolved/external imports.\n4. Things to watch: Important assumptions, side effects, error paths, security concerns, or complex logic.\n\nFile: {file_info['path']}\nExtension: {file_info['extension']}\nLines: {file_info['lines']}\nBytes: {file_info['size']}\nImports/dependencies detected: {json.dumps(file_info['imports'], ensure_ascii=False)}\nResolved project links: {json.dumps(file_info['dependencies'], ensure_ascii=False)}\nSymbols detected: {json.dumps(file_info['symbols'], ensure_ascii=False)}\n\nSOURCE EVIDENCE:\n{content}\n"""


def analysis_context(root: Path, info: dict) -> str:
    path = root / info["path"]
    text = read_text(path)
    if info["size"] <= SMALL_FILE_BYTES:
        return text
    lines = text.splitlines()
    # Keep structural lines (imports, declarations, labels), plus beginning and ending excerpts.
    structural = []
    for i, line in enumerate(lines):
        if re.match(r"^\s*(import\s|from\s|#\s*include|require\s*\(|(?:export\s+)?(?:async\s+)?(?:function|class)\s|(?:async\s+)?def\s|class\s|(?:public|private|protected|static)\s|[\w.$]+:\s*(?:$|;))", line):
            structural.append((i + 1, line[:500]))
    head = [(i + 1, line[:500]) for i, line in enumerate(lines[:45])]
    tail_start = max(0, len(lines) - 30)
    tail = [(tail_start + i + 1, line[:500]) for i, line in enumerate(lines[tail_start:])]
    merged = {}
    for n, line in head + structural + tail:
        merged[n] = line
    ordered = sorted(merged.items())
    # Bound prompt size even for generated/minified or unusually declaration-heavy files.
    if len(ordered) > 220:
        ordered = ordered[:140] + ordered[-70:]
    return "\n".join(f"{n:>6}: {line}" for n, line in ordered) + f"\n\n[Context excerpt: {len(ordered)} of {len(lines)} lines; full file not transmitted.]"


class AtlasHandler(BaseHTTPRequestHandler):
    server_version = "CodeAtlas/1.0"

    def log_message(self, fmt, *args):
        return

    def _headers(self, status=200, content_type="application/json; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "null")
        self.end_headers()

    def _json(self, obj, status=200):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._headers(status)
        self.wfile.write(data)

    def _body(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length > 1024 * 1024:
            raise ValueError("Request body is too large.")
        return json.loads(self.rfile.read(length) or b"{}")

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "null")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def do_GET(self):
        route = urlparse(self.path).path
        if route == "/":
            self._headers(200, "text/html; charset=utf-8")
            self.wfile.write(HTML.encode("utf-8"))
        elif route == "/api/models":
            try:
                req = urllib.request.Request(OLLAMA_URL + "/api/tags", headers={"Accept": "application/json"})
                with urllib.request.urlopen(req, timeout=4) as response:
                    data = json.loads(response.read().decode("utf-8"))
                self._json({"models": [{"name": m.get("name", "") } for m in data.get("models", []) if m.get("name")]})
            except Exception as exc:
                self._json({"error": f"Cannot reach Ollama at {OLLAMA_URL}: {exc}"}, 503)
        else:
            self._json({"error": "Not found"}, 404)

    def do_POST(self):
        route = urlparse(self.path).path
        try:
            data = self._body()
            if route == "/api/scan":
                self.scan_project(data)
            elif route == "/api/analyze":
                self.analyze_file(data)
            else:
                self._json({"error": "Not found"}, 404)
        except (ValueError, OSError, json.JSONDecodeError) as exc:
            self._json({"error": str(exc)}, 400)
        except Exception as exc:
            try:
                self._json({"error": f"Unexpected server error: {exc}"}, 500)
            except Exception:
                pass

    def scan_project(self, data):
        raw = data.get("path", "")
        if not isinstance(raw, str) or not raw.strip():
            raise ValueError("Project path is required.")
        root = normalize_project_path(raw)
        if not root.exists() or not root.is_dir():
            raise ValueError(f"The selected path does not exist or is not a directory: {root}")
        records, skipped = [], 0
        for current, dirs, names in os.walk(root, followlinks=False):
            dirs[:] = sorted(d for d in dirs if not is_ignored_dir(d))
            for name in sorted(names):
                path = Path(current) / name
                if path.suffix not in SOURCE_EXTENSIONS or path.suffix.lower() in IGNORED_SUFFIXES:
                    continue
                try:
                    if path.is_symlink() or path.stat().st_size > MAX_FILE_BYTES:
                        skipped += 1
                        continue
                    text = read_text(path)
                    rel = path.relative_to(root).as_posix()
                    imports = extract_imports(text, path.suffix)
                    records.append({"path": rel, "extension": path.suffix, "lines": len(text.splitlines()),
                                    "size": path.stat().st_size, "imports": imports,
                                    "symbols": extract_symbols(text, path.suffix), "dependencies": [], "analysis": ""})
                    if len(records) >= MAX_FILES:
                        skipped += 1
                        break
                except (OSError, UnicodeError, ValueError):
                    skipped += 1
            if len(records) >= MAX_FILES:
                break
        known = {r["path"] for r in records}
        for record in records:
            record["dependencies"] = resolve_dependencies(record["path"], record["imports"], known)
        edge_count = sum(len(r["dependencies"]) for r in records)
        self._json({"root": str(root), "files": records, "edges": edge_count, "skipped": skipped})

    def analyze_file(self, data):
        raw_root, rel, model = data.get("path"), data.get("file"), data.get("model")
        if not all(isinstance(x, str) and x.strip() for x in (raw_root, rel, model)):
            raise ValueError("Project path, file path, and model are required.")
        root = normalize_project_path(raw_root)
        target = (root / rel).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            raise ValueError("The requested file is outside the project directory.")
        if not target.is_file() or target.is_symlink():
            raise ValueError("The requested source file is not available.")
        if target.stat().st_size > MAX_FILE_BYTES:
            raise ValueError("File exceeds the 2 MB analysis safety limit.")
        text = read_text(target)
        ext = target.suffix
        imports = extract_imports(text, ext)
        info = {"path": Path(rel).as_posix(), "extension": ext, "lines": len(text.splitlines()), "size": target.stat().st_size,
                "imports": imports, "symbols": extract_symbols(text, ext), "dependencies": []}
        context = analysis_context(root, info)
        prompt = make_prompt(info, context)
        payload = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}], "stream": True,
                              "options": {"temperature": 0.2}}, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(OLLAMA_URL + "/api/chat", data=payload,
                                         headers={"Content-Type": "application/json", "Accept": "application/x-ndjson"})
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                for raw_line in response:
                    if not raw_line.strip():
                        continue
                    try:
                        chunk = json.loads(raw_line.decode("utf-8"))
                    except json.JSONDecodeError:
                        continue
                    content = chunk.get("message", {}).get("content", "")
                    if content:
                        self.wfile.write(("data: " + json.dumps({"token": content}, ensure_ascii=False) + "\n\n").encode("utf-8"))
                        self.wfile.flush()
                    if chunk.get("done"):
                        self.wfile.write(b"data: {\"done\":true}\n\n")
                        self.wfile.flush()
                        break
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:1000]
            self.wfile.write(("data: " + json.dumps({"error": f"Ollama returned HTTP {exc.code}: {detail}"}) + "\n\n").encode())
            self.wfile.flush()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            try:
                self.wfile.write(("data: " + json.dumps({"error": f"Ollama connection/timeout error: {exc}"}) + "\n\n").encode())
                self.wfile.flush()
            except OSError:
                pass


def main():
    parser = argparse.ArgumentParser(description="Local source-code explorer and Ollama analysis UI")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="HTTP port (default: 8765)")
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), AtlasHandler)
    print(f"{APP_NAME} is running at http://{args.host}:{args.port}")
    print("Ollama endpoint:", OLLAMA_URL)
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Code Atlas…")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
