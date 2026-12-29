"""案件ごとの進行管理。ファイルは追跡中のものだけを移動し、既存資料の混入を防ぐ。"""
import datetime, os, shutil, tempfile, zipfile
from pathlib import Path
from order import phase, sequence, describe, STAGES
from gallery import render

DB='制作進捗.json'

def run(api,root,s,a):
    tasks,inside,require,sha,read,write,validate,verify_links,publish=api
    rows=tasks(s);order=sequence(rows)
    def file(rel):return inside(root,rel)
    db=file(DB)
    state=read(db) if db.exists() else {'資料':{},'履歴':[],'生成物':{}}
    records=state['資料']
    def paths():
        index={}
        for k,r in records.items():
            for i,v in enumerate(r['案'],1):
                name=Path(k)
                if i==r.get('採用') and k in rows:
                    folder='制作中/再確認' if r.get('影響') else '決定稿/採用中'
                    dst=folder+'/'+k
                else:
                    folder='制作中/検討案' if i==r.get('検討') and k in rows else '没'
                    dst=f'{folder}/{name.parent.as_posix()}/{name.stem}_第{i:03}案{name.suffix}'
                index[k,i]=(dst,v['SHA256'])
        return index
    old={}
    for k,r in records.items():
        for i,v in enumerate(r['案'],1):
            rel=v['場所']
            require(rel.split('/')[0] in ['没','制作中','決定稿'],'案の保存先が不正')
            f=file(rel)
            require(f.is_file() and sha(f)==v['SHA256'],'案が移動または変更されました '+rel)
            old[k,i]=f
    previous=state.get('設定',s)
    if previous!=s:
        require(a.action=='plan','設定変更を確認して plan を実行してください')
        for k,r in records.items():
            if k in rows and (r.get('採用') or r.get('検討')):
                if any(previous.get(opt)!=s.get(opt) for opt in ('基準身長_cm','上端の定義','基準線_y','キャラクター','頭身目安')):
                    r['影響']=['基準の変更']
                elif any(x not in state.get('順序',[]) for x in order[:order.index(k)]):
                    r['影響']=['前工程の追加']
                elif k not in state.get('順序',[]):
                    r['影響']=['再有効化']
    def status(k):
        r=records.get(k,{})
        if r.get('影響'):return '要再確認'
        if r.get('検討'):return '確認待ち'
        return '採用済み' if r.get('採用') else '未作成'
    def current():return next((k for k in order if status(k)!='採用済み'),None)
    def show():
        k=current()
        if k:
            p=phase(k);r=records.get(k,{})
            print('次の候補',order.index(k)+1,'/',len(order),k,status(k),'第%d案'%(r.get('検討') or r.get('採用') or len(r.get('案',[]))+1))
            print('理由',STAGES[p][1]);print('確認',rows[k][2])
            if r.get('影響'):print('変更元',r['影響'])
        else:print('全資料が採用済み。最終検品・発行へ')
    if a.action=='status':
        show()
        for k in order:
            r=records.get(k,{})
            if r.get('影響'):print('影響を確認',k)
            if a.file and k in a.file:
                for i,v in enumerate(r.get('案',[]),1):print(i,v['場所'],v['メモ'])
        return
    if a.action in ('check','publish'):
        for key,r in records.items():
            if key in rows and r.get('採用'):
                v=r['案'][r['採用']-1]
                if v.get('作業元') and r.get('採用')==len(r['案']) and file('制作中/'+key).exists():
                    require(sha(file('制作中/'+key))==v['SHA256'],'作業元の変更あり・再承認が必要 '+key)
        missing=[k for k in order if status(k)!='採用済み']
        require(not missing,'未承認または再確認が必要 '+str(missing))
        entries={}
        for k in order:
            r=records[k];v=r['案'][r['採用']-1]
            validate(file(v['場所']),s,k)
            entries[k]={**v,'根拠':r['採用根拠'],'案番号':r['採用']}
        if a.action=='publish':
            publish(root,s,entries,a.version or '')
        print('検品通過',len(entries));return
    source={}
    if a.action not in ('init','plan'):
        keys=[Path(k).as_posix() for k in (a.file or [current() or ''])]
        require(len(keys)==1 or a.action=='approve','1件ずつ指定してください')
        if len(keys)>1:keys.sort(key=lambda k:order.index(k))
        require(len(set(keys))==len(keys),'資料指定が重複しています')
        for k in keys:
            require(k in rows,'無効な資料 '+k)
            r=records.setdefault(k,{'案':[]})
            seq=r['案'];cursor=r.get('検討') or r.get('採用') or len(seq)
            n=a.number if a.number is not None else cursor
            changed=[]
            if a.action!='reject':
                need=current()
                if need and order.index(k)>order.index(need):
                    print('先に進めます。後で見比べる資料',need)
            if a.action=='back':
                require(a.steps>0,'戻る数を確認してください')
                n=cursor-a.steps
                require(1<=n<=len(seq),'その案はありません')
                if n==r.get('採用'):r.pop('検討',None)
                else:r['検討']=n
            elif a.action=='reject':
                require(r.get('検討'),'検討中の案がありません')
                n=r.pop('検討')
                if not r.get('採用'):r.pop('影響',None)
            elif a.action=='add' or (a.action=='approve' and a.number is None and not r.get('検討') and not r.get('影響')):
                f=Path(a.src).resolve() if a.src else file('制作中/'+k)
                require(f.is_file() and f.stat().st_size and f.suffix.lower()==Path(k).suffix,'入力形式を確認 '+str(f))
                require(a.origin,'出典を指定してください')
                if a.action=='approve':validate(f,s,k)
                n=len(seq)+1;source[k,n]=f
                seq.append({'作業元':not bool(a.src),'出典':a.origin,'メモ':a.note or '','SHA256':sha(f)})
                r['検討']=n
            if a.action in ('approve','review'):
                require(a.note and a.note.strip() and '{{' not in a.note,'採用または影響判断の根拠が必要')
                if a.action=='review':
                    require(r.get('影響') and a.verdict,'影響の有無を指定してください')
                    if a.verdict=='redo':
                        r['影響']=['要修正 '+a.note]
                    else:
                        r.pop('影響')
                        r['再確認根拠']=a.note
                else:
                    require(1<=n<=len(seq),'案番号を確認してください')
                    validate(source.get((k,n)) or old[k,n],s,k)
                    if (r.get('採用') and r.get('採用')!=n) or r.get('影響'):
                        for other in order[order.index(k)+1:]:
                            y=records.get(other,{})
                            if y.get('採用') or y.get('検討'):
                                if k not in y.setdefault('影響',[]):y['影響'].append(k)
                                changed.append(other)
                    r.update(採用=n,採用根拠=a.note)
                    r.pop('検討',None);r.pop('影響',None)
            state['履歴'].append(dict(日時=datetime.datetime.now().isoformat(timespec='seconds'),操作=a.action,項目=k,案=n,根拠=a.note,判定=a.verdict,影響確認=changed))
            print(k,'第%d案'%n,a.action)
            if changed:print('後続の全資料を再確認',changed)
    new=paths()
    entries={};cards=[];lines=['# 制作状況','']
    for k in order:
        r=records.get(k,{});n=r.get('採用');label=status(k)
        if n and not r.get('影響'):
            v=r['案'][n-1];entries[k]={'採用':n,'出典':v['出典'],'根拠':r['採用根拠'],'SHA256':v['SHA256']}
        lines.append(f'- {k}　{label}　'+rows[k][2])
    for k,(sec,title,_) in rows.items():
        x=entries.get(k)
        cards.append(dict(section=sec,title=title,path='採用中/'+k if x else '',origin=(x['出典']+'・第%d案'%x['採用']+('（改訂案を検討中）' if status(k)=='確認待ち' else '')) if x else '制作順 %02d'%(order.index(k)+1),status='採用済み' if x else status(k)))
    state.update(順序=order,設定=s,次=current())
    for (k,n),(path,h) in new.items():records[k]['案'][n-1]['場所']=path
    previous_files=state['生成物']
    with tempfile.TemporaryDirectory(dir=root,prefix='.prepare-') as tmp:
        stage=Path(tmp)
        outputs={'決定稿/一覧.html':render(dict(s,版=f'{len(entries)}/{len(rows)} 件採用'),cards),'制作順.md':describe(order),'進捗.md':'\n'.join(lines)}
        for path,text in outputs.items():
            f=stage/path;f.parent.mkdir(exist_ok=True,parents=True);f.write_text(text,encoding='utf8')
        write(stage/'承認台帳.json',entries)
        outputs['承認台帳.json']=''
        for path in outputs:
            f=file(path)
            if f.exists():
                require(path in previous_files and sha(f)==previous_files[path],'管理外または直接変更されたファイル '+path)
        state['生成物']={path:sha(stage/path) for path in outputs}
        write(stage/DB,state)
        changes=[]
        for ident,(rel,h) in new.items():
            target=file(rel)
            src=source.get(ident) or old[ident]
            if src==target and ident in old:continue
            changes.append((src,target,ident,h))
        reserved={old[i] for _,_,i,_ in changes if i in old}
        for src,target,i,h in changes:
            require(not target.exists() or target in reserved,'既存ファイルと衝突 '+str(target))
            target.parent.mkdir(parents=True,exist_ok=True)
        # Keep every original until all new files and links have been verified.
        for j,(src,target,i,h) in enumerate(changes):
            pending=stage/('copy'+str(j));shutil.copy2(src,pending)
            require(sha(pending)==h,'コピー照合失敗')
        backups=[];installed=[]
        backup=Path(tempfile.mkdtemp(dir=root,prefix='.rollback-'))
        try:
            for path in list(reserved)+[file(k) for k in [*outputs,DB]]:
                if path.exists():
                    tmpfile=backup/str(len(backups));path.rename(tmpfile);backups.append((tmpfile,path))
            for j,(_,target,_,_) in enumerate(changes):
                (stage/('copy'+str(j))).rename(target);installed.append(target)
            for name in [*outputs,DB]:
                target=file(name);target.parent.mkdir(parents=True,exist_ok=True)
                (stage/name).rename(target);installed.append(target)
            verify_links(file('決定稿/一覧.html'))
        except BaseException:
            for j,path in enumerate(reversed(installed)):path.rename(stage/('failed'+str(j)))
            for tmpfile,path in reversed(backups):tmpfile.rename(path)
            raise
        finally:
            if not any(backup.iterdir()):backup.rmdir()
        if backup.exists():shutil.rmtree(backup)
    show()

