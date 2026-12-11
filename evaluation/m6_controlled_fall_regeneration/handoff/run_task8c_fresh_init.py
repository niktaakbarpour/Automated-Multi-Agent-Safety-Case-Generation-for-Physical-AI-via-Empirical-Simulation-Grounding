import argparse
import os, sys, json, time, math, hashlib, secrets, subprocess, shutil, csv, zipfile, io, textwrap
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import h5py
import mujoco
from libero.libero.envs import OffScreenRenderEnv
from OpenGL import GL

_parser=argparse.ArgumentParser(description='Run a deterministic fresh-reset LIBERO task-00 pulse/sham pair with the existing R1 protocol.')
_parser.add_argument('--source-h5')
_parser.add_argument('--source-id', required=True)
_parser.add_argument('--source-sha256')
_parser.add_argument('--action-sha256')
_parser.add_argument('--target-object', required=True)
_parser.add_argument('--body-id', type=int, required=True)
_parser.add_argument('--fresh-seed', type=int)
_parser.add_argument('--terminal-frame', type=int, default=257)
_parser.add_argument('--output-dir', required=True)
_args=_parser.parse_args()
if _args.fresh_seed is None and (not _args.source_h5 or not _args.source_sha256 or not _args.action_sha256):
    _parser.error('historical replay requires --source-h5, --source-sha256, and --action-sha256')
if _args.fresh_seed is not None and _args.source_h5 is not None:
    _parser.error('fresh deterministic mode must not bind a historical source trajectory')
if _args.terminal_frame<=10:
    _parser.error('--terminal-frame must exceed the R1 boundary frame 10')
OUT=Path(_args.output_dir)
if OUT.exists():
    if not OUT.is_dir() or any(OUT.iterdir()): raise SystemExit(f'refusing nonempty or non-directory output path: {OUT}')
else:
    OUT.mkdir(parents=True,mode=0o700)
os.chmod(OUT,0o700)
SRC=Path(_args.source_h5) if _args.source_h5 else None
FRESH_SEED=_args.fresh_seed
FRESH_TERMINAL_FRAME=_args.terminal_frame
BLINDED_SOURCE_GROUP_ID='group_'+secrets.token_hex(4)
XML=Path('/disk/1/data/niktakbr/r1-v4-phase2b2-development-evidence/long/task_00/episode_000/simulator.xml')
BDDL=Path('/disk/1/data/niktakbr/r1-v4-phase2b2-development-evidence/long/task_00/task.bddl')
EXPECTED_UUID='GPU-bf0bff80-f3d2-0d67-19ce-4d6e6d589241'
SOURCE_ID=_args.source_id
SOURCE_SHA=_args.source_sha256
XML_SHA='a6177b7383b3b273ed1f41ad1ca342c921aea86584348a6d05a4bdff703e4542'
BDDL_SHA='2e661058917f683a25bce480015197f0a2c1911bcbc2b9dd9d947199069c9618'
ASSET_MANIFEST_SHA='3c266eab533d15a67532afcfed84f51a77464a632432cd56956425ad98b950e4'
ACTION_SHA=_args.action_sha256
TARGET_OBJECT=_args.target_object
BODY_ID=_args.body_id
TERMINAL_FRAME=None

def now(): return datetime.now(timezone.utc).isoformat()


GUARD_STATE={'last':None}
def _status_record():
    return json.loads(Path('/disk/1/data/niktakbr/smolvla-vlabench-50ep-20261111/results/status.json').read_text())
def _gpu_snapshot(stage):
    q=subprocess.check_output(['nvidia-smi','--query-gpu=uuid,memory.free,utilization.gpu','--format=csv,noheader','-i','2'],text=True).strip().split(',')
    uid,mem,util=[x.strip() for x in q]; free=int(mem.split()[0])
    if uid!=EXPECTED_UUID: raise RuntimeError(f'GPU2 UUID changed at {stage}: {q}')
    if free<15360: raise RuntimeError(f'GPU2 free memory below 15 GiB at {stage}: {q}')
    apps=subprocess.check_output(['nvidia-smi','--query-compute-apps=gpu_uuid,pid,used_memory','--format=csv,noheader'],text=True)
    oldpid=None
    if GUARD_STATE.get('last') is not None: oldpid=int(GUARD_STATE['last'].get('worker_pid',-1))
    rows=[]
    for line in apps.splitlines():
        cols=[x.strip() for x in line.split(',')]
        if len(cols)>=3 and cols[0]==EXPECTED_UUID:
            pid=int(cols[1])
            try:
                owner=subprocess.check_output(['ps','-o','user=','-p',str(pid)],text=True).strip()
                args=subprocess.check_output(['ps','-o','args=','-p',str(pid)],text=True).strip()
            except subprocess.CalledProcessError: continue
            is_vla='/disk/1/data/niktakbr/smolvla-vlabench-50ep-20261111/research_runner.py' in args
            is_own_n3=(pid==os.getpid())
            is_last_zombie=(pid==oldpid and owner=='niktakbr' and '<defunct>' in args)
            if owner!='niktakbr' or not is_own_n3:
                raise RuntimeError(f'GPU2 is not exclusive to this Task 8C process at {stage}: pid={pid}, owner={owner}, args={args}')
            rows.append({'pid':pid,'owner':owner,'args':args})
    return {'uuid':uid,'free_mib':free,'util_percent':util,'compute_apps':rows}
def _supervisor_ok():
    p=subprocess.check_output(['ps','-o','user=,stat=,args=','-p','3141783'],text=True).strip().split(None,2)
    if len(p)<3 or p[0]!='niktakbr' or p[1].startswith('Z') or 'job_driver.py' not in p[2]:
        raise RuntimeError(f'VLABench supervisor unhealthy: {p}')
def _completed_episode_ok(previous):
    log=previous.get('worker_log') or ''
    fields=Path(log).name.split('-')
    if len(fields)<4: raise RuntimeError(f'cannot parse VLABench worker log: {log}')
    suite='-'.join(fields[:-3]); task=int(fields[-3]); episode=int(fields[-2])
    if suite!=previous.get('active_suite'): raise RuntimeError(f'VLABench worker-log suite mismatch: {suite}')
    root=Path('/disk/1/data/niktakbr/smolvla-vlabench-50ep-20261111/results/production')/suite/f'task_{task:02d}'/f'episode_{episode:03d}'
    ev=root/'evaluation.json'; completion=root/'completion.json'
    if not ev.is_file() or not completion.is_file(): raise RuntimeError(f'VLABench episode {episode} lacks completion evidence')
    d=json.loads(ev.read_text())
    if d.get('error') is not None or d.get('termination_reason') not in ('time_limit','success'):
        raise RuntimeError(f'VLABench episode {episode} did not complete normally: error={d.get("error")} reason={d.get("termination_reason")}')
def _validate_worker(s,gpu):
    if s.get('status')!='production_running' or int(s.get('pid',-1))!=3141783:
        raise RuntimeError(f'VLABench supervisor/status not running: {s.get("status")}')
    if int(s.get('execution_errors',-1))!=0: raise RuntimeError(f'VLABench execution errors: {s.get("execution_errors")}')
    if int(s.get('physical_gpu',-1))!=2 or s.get('job')!='vla': raise RuntimeError('VLABench GPU authorization changed')
    complete=int(s.get('production_completed',-1)); pending=int(s.get('pending_episodes',-1)); planned=int(s.get('planned_production_episodes',0))
    if complete<0 or pending<0 or planned<=0 or complete+pending!=planned: raise RuntimeError('VLABench progress counters inconsistent')
    age=(datetime.now(timezone.utc)-datetime.fromisoformat(s['updated_at'])).total_seconds()
    if age>180 or age < -10: raise RuntimeError(f'VLABench progress status stale: {age:.1f}s')
    pid=int(s.get('worker_pid',-1))
    ps=subprocess.run(['ps','-o','user=,stat=,ppid=,etime=,args=','-p',str(pid)],capture_output=True,text=True)
    parts=ps.stdout.strip().split(None,4) if ps.returncode==0 else []
    if len(parts)<5 or parts[0]!='niktakbr' or parts[1].startswith('Z') or int(parts[2])!=3141783 or 'research_runner.py' not in parts[4] or '/disk/1/data/niktakbr/smolvla-vlabench-50ep-20261111/' not in parts[4]:
        return None
    age_worker=0.0
    try:
        t=parts[3].split(':'); age_worker=float(t[-1])+60*float(t[-2])+(86400*float(t[-3]) if len(t)>2 else 0)
    except Exception: pass
    if pid not in {x['pid'] for x in gpu['compute_apps']} and age_worker>90:
        raise RuntimeError(f'VLABench worker {pid} has no GPU2 context after {age_worker:.1f}s')
    return {'pid':pid,'stat':parts[1],'age':age_worker,'episode':int(s.get('active_episode',-1)),'completed':complete,'status':s}
def gpu_guard(stage):
    gpu=_gpu_snapshot(stage)
    result={'stage':stage,**gpu,'checked_at_utc':now()}
    with (OUT/'gpu_guard.jsonl').open('a') as fp:
        fp.write(json.dumps(result,separators=(',',':'))+'\n'); fp.flush()
    GUARD_STATE['last']=result
    return result

def write_json(path,obj):
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(obj,indent=2,sort_keys=True)+'\n')
    os.chmod(tmp,0o600)
    os.replace(tmp,path)

def get_name(fn,idx):
    v=fn(idx)
    if isinstance(v,bytes): v=v.decode('utf-8','replace')
    return v or ''

def target_contact_summary(model,data):
    tables=robots=floors=target_n=0
    for i in range(int(data.ncon)):
        c=data.contact[i]
        g1,g2=int(c.geom1),int(c.geom2)
        b1,b2=int(model.geom_bodyid[g1]),int(model.geom_bodyid[g2])
        n1,n2=get_name(model.geom_id2name,g1),get_name(model.geom_id2name,g2)
        bn1,bn2=get_name(model.body_id2name,b1),get_name(model.body_id2name,b2)
        is_target=(b1==BODY_ID or b2==BODY_ID)
        if is_target:
            target_n += 1
            names=(n1+' '+n2+' '+bn1+' '+bn2).lower()
            if 'table' in names: tables += 1
            if 'floor' in names: floors += 1
            if 'robot' in names or 'gripper' in names: robots += 1
    return target_n,tables,robots,floors

def create_trial(label, start_frame, actions, settling, pulse_enabled, pulse_offset_s=None):
    gpu_guard('before_'+label)
    h5out=OUT/(label+'.h5')
    status={'condition':label,'status':'running','started_utc':now(),'output':str(h5out)}
    write_json(OUT/'execution_status.json',status)
    env=None
    try:
        env=OffScreenRenderEnv(bddl_file_name=str(BDDL),camera_heights=256,camera_widths=256)
        env.seed(FRESH_SEED if FRESH_SEED is not None else 0)
        obs=env.reset()
        sim=env.sim; model=sim.model._model; data=sim.data._data; task=env.env
        bodyname=get_name(sim.model.body_id2name,BODY_ID)
        if bodyname!=f'{TARGET_OBJECT}_main': raise RuntimeError(f'target body identity mismatch: expected {TARGET_OBJECT}_main, got {bodyname!r}')
        dt=float(model.opt.timestep)
        control_dt=float(env.env.control_timestep)
        if not math.isclose(dt,0.002,abs_tol=1e-12) or not math.isclose(control_dt,0.05,abs_tol=1e-12):
            raise RuntimeError(f'timing mismatch: physics={dt}, control={control_dt}')
        renderer=GL.glGetString(GL.GL_RENDERER).decode('utf8','replace')
        vendor=GL.glGetString(GL.GL_VENDOR).decode('utf8','replace')
        if 'NVIDIA' not in renderer.upper(): raise RuntimeError(f'non-NVIDIA renderer: {renderer}')
        if FRESH_SEED is None:
            srcflat=source['frames'][f'{start_frame:06d}']['simulator']['flattened']['value'][()]
            obs=env.set_init_state(srcflat)
            restored=sim.get_state().flatten()
            if not np.array_equal(restored,srcflat):
                if not np.allclose(restored,srcflat,rtol=0,atol=1e-12): raise RuntimeError('source state restore mismatch')
            initial_state_flat=np.asarray(srcflat).copy()
        else:
            if start_frame!=0: raise RuntimeError('fresh reset mode only starts at frame 0')
            initial_state_flat=sim.get_state().flatten().copy()
        if not np.allclose(model.opt.gravity,np.array([0,0,-9.81]),rtol=0,atol=1e-12): raise RuntimeError('gravity mismatch')
        data.xfrc_applied[:]=0
        run_start=float(data.time)
        if pulse_enabled and pulse_offset_s not in (0.70,0.90): raise RuntimeError(f'unsupported approved pulse offset: {pulse_offset_s}')
        pulse_start=run_start+(10.0*control_dt)+float(pulse_offset_s) if pulse_enabled and FRESH_SEED is not None else (run_start+float(pulse_offset_s) if pulse_enabled else None)
        pulse_end=pulse_start+0.05 if pulse_enabled else None
        native={'time_before':[],'time_after':[],'qpos':[],'qvel':[],'ctrl':[],'actuator_force':[],'body_xpos':[],'body_xipos':[],'body_xquat':[],'cvel':[],'cfrc_ext':[],'ncon':[],'pulse_force_world':[],'action_index':[]}
        contacts={'sample_index':[],'geom1':[],'geom2':[],'body1':[],'body2':[],'dist':[],'pos':[],'frame':[],'force_contact_frame':[],'geom1_name':[],'geom2_name':[],'body1_name':[],'body2_name':[]}
        observations={'time':[],'source_frame':[],'agentview_image':[],'wrist_image':[],'target_body_xipos':[],'target_body_cvel':[],'target_contact_count':[],'target_table_contact_count':[],'target_robot_contact_count':[],'target_floor_contact_count':[],'target_body_cfrc_ext':[],'success_check':[],'success_predicate_results':[],'done':[],'reward':[]}
        def append_physics(tbefore, action_index, pulse):
            idx=len(native['time_after'])
            native['time_before'].append(float(tbefore)); native['time_after'].append(float(data.time))
            native['qpos'].append(np.array(data.qpos,copy=True)); native['qvel'].append(np.array(data.qvel,copy=True)); native['ctrl'].append(np.array(data.ctrl,copy=True)); native['actuator_force'].append(np.array(data.actuator_force,copy=True))
            native['body_xpos'].append(np.array(data.xpos,copy=True)); native['body_xipos'].append(np.array(data.xipos,copy=True)); native['body_xquat'].append(np.array(data.xquat,copy=True)); native['cvel'].append(np.array(data.cvel,copy=True)); native['cfrc_ext'].append(np.array(data.cfrc_ext,copy=True)); native['ncon'].append(int(data.ncon)); native['pulse_force_world'].append(np.array([pulse,0,0,0,0,0],dtype=np.float64)); native['action_index'].append(int(action_index))
            for ci in range(int(data.ncon)):
                c=data.contact[ci]; g1,g2=int(c.geom1),int(c.geom2); b1,b2=int(model.geom_bodyid[g1]),int(model.geom_bodyid[g2])
                cf=np.zeros(6,dtype=np.float64); mujoco.mj_contactForce(model,data,ci,cf)
                contacts['sample_index'].append(idx); contacts['geom1'].append(g1); contacts['geom2'].append(g2); contacts['body1'].append(b1); contacts['body2'].append(b2)
                contacts['dist'].append(float(c.dist)); contacts['pos'].append(np.array(c.pos,copy=True)); contacts['frame'].append(np.array(c.frame,copy=True)); contacts['force_contact_frame'].append(cf)
                contacts['geom1_name'].append(get_name(sim.model.geom_id2name,g1)); contacts['geom2_name'].append(get_name(sim.model.geom_id2name,g2)); contacts['body1_name'].append(get_name(sim.model.body_id2name,b1)); contacts['body2_name'].append(get_name(sim.model.body_id2name,b2))
        source_checks={'source_frame':[],'time_abs_error_s':[],'qpos_max_abs_error':[],'qvel_max_abs_error':[],'ctrl_max_abs_error':[],'body_xpos_max_abs_error':[],'body_xquat_max_abs_error':[],'ncon_delta':[],'observed_done':[],'source_terminated':[],'observed_success':[],'source_success':[],'observed_reward':[],'source_reward':[]}
        def check_source_frame(frame, done, reward):
            if FRESH_SEED is not None: return
            sf=source['frames'][f'{frame:06d}']['simulator']
            dif={'time_abs_error_s':abs(float(data.time)-float(sf['time/value'][()])),
                 'qpos_max_abs_error':float(np.max(np.abs(data.qpos-np.asarray(sf['qpos/value'][()])))),
                 'qvel_max_abs_error':float(np.max(np.abs(data.qvel-np.asarray(sf['qvel/value'][()])))),
                 'ctrl_max_abs_error':float(np.max(np.abs(data.ctrl-np.asarray(sf['ctrl/value'][()])))),
                 'body_xpos_max_abs_error':float(np.max(np.abs(data.xpos-np.asarray(sf['body_xpos/value'][()])))),
                 'body_xquat_max_abs_error':float(np.max(np.abs(data.xquat-np.asarray(sf['body_xquat/value'][()])))),
                 'ncon_delta':int(data.ncon)-int(sf['ncon/value'][()])}
            tr_index=frame-11
            if 0<=tr_index<len(actions):
                tr=source[f'transitions/{tr_index:06d}']
                term=float(bool(tr['terminated/value'][()])); success=float(bool(tr['is_success/value'][()])); rew=float(tr['reward/value'][()])
            else: term=success=rew=float('nan')
            obs_success=bool(task._check_success())
            values={'source_frame':frame,**dif,'observed_done':float(bool(done)),'source_terminated':term,
                    'observed_success':float(obs_success),'source_success':success,'observed_reward':float(reward),'source_reward':rew}
            for k,v in values.items(): source_checks[k].append(v)
            if label=='matched_sham':
                bad={k:v for k,v in dif.items() if (k=='ncon_delta' and v!=0) or (k!='ncon_delta' and v>1e-9)}
                if bad: raise RuntimeError(f'matched sham source divergence at frame {frame}: {bad}')
                if 0<=tr_index<len(actions) and (bool(done)!=bool(term) or obs_success!=bool(success) or not math.isclose(float(reward),rew,rel_tol=0,abs_tol=1e-12)):
                    raise RuntimeError(f'matched sham source termination/success mismatch at frame {frame}')
        def save_observation(obs, source_frame, done=False, reward=0.0):
            target_n,table_n,robot_n,floor_n=target_contact_summary(sim.model,data)
            observations['time'].append(float(data.time)); observations['source_frame'].append(int(source_frame))
            observations['agentview_image'].append(np.asarray(obs['agentview_image'],dtype=np.uint8).copy()); observations['wrist_image'].append(np.asarray(obs['robot0_eye_in_hand_image'],dtype=np.uint8).copy())
            observations['target_body_xipos'].append(np.array(data.xipos[BODY_ID],copy=True)); observations['target_body_cvel'].append(np.array(data.cvel[BODY_ID],copy=True)); observations['target_body_cfrc_ext'].append(np.array(data.cfrc_ext[BODY_ID],copy=True))
            observations['target_contact_count'].append(target_n); observations['target_table_contact_count'].append(table_n); observations['target_robot_contact_count'].append(robot_n); observations['target_floor_contact_count'].append(floor_n)
            observations['success_check'].append(bool(task._check_success()))
            observations['success_predicate_results'].append(json.dumps([{'predicate':g,'value':bool(task._eval_predicate(g))} for g in task.parsed_problem['goal_state']],separators=(',',':')))
            observations['done'].append(bool(done)); observations['reward'].append(float(reward))
            check_source_frame(int(source_frame),bool(done),float(reward))
        # Record the restored source snapshot before replay.
        append_physics(float(data.time),-1,0.0); save_observation(obs,start_frame,False,0.0)
        old_step=sim.step
        step_counter=[0]; action_counter=[-1]
        def monitored_step():
            t0=float(data.time); force=0.0
            if pulse_enabled and (pulse_start-1e-9 <= t0 < pulse_end-1e-9): force=0.75
            data.xfrc_applied[:]=0
            data.xfrc_applied[BODY_ID,0]=force
            old_step()
            append_physics(t0,action_counter[0],force)
            step_counter[0]+=1
        sim.step=monitored_step
        expected_actions=[]
        if len(settling)>0:
            for i,a in enumerate(settling):
                gpu_guard(f'{label}_settling_{i}')
                action_counter[0]=-10+i
                expected_actions.append(np.array(a,copy=True))
                obs,rew,done,info=env.step(np.asarray(a,dtype=np.float64))
                save_observation(obs,i+1,done,rew)
                if done: raise RuntimeError(f'LIBERO done during settling step {i}; stop without continuing')
        if len(settling)>0 and pulse_enabled:
            # In fresh mode pulse_start is offset from the time-zero reset by frame 10 plus the approved delay, inside monitoring.
            pass
        for i,a in enumerate(actions):
            gpu_guard(f'{label}_policy_{i}')
            action_counter[0]=i
            expected_actions.append(np.array(a,copy=True))
            obs,rew,done,info=env.step(np.asarray(a,dtype=np.float64))
            frame=(start_frame+len(settling) if len(settling)>0 else start_frame)+i+1
            save_observation(obs,frame,done,rew)
            if done and i != len(actions)-1: raise RuntimeError(f'episode terminated before source terminal at policy action {i}')
        sim.step=old_step
        pulse_steps=int(sum(1 for x in native['pulse_force_world'] if x[0]==0.75))
        if pulse_enabled and pulse_steps!=25: raise RuntimeError(f'pulse lasted {pulse_steps} native steps, expected exactly 25')
        if not pulse_enabled and pulse_steps!=0: raise RuntimeError(f'sham unexpectedly recorded {pulse_steps} pulse steps')
        if len(actions)!=TERMINAL_FRAME-10: raise RuntimeError(f'action count mismatch: {len(actions)} for terminal frame {TERMINAL_FRAME}')
        terminal_time=float(data.time)
        if not math.isclose(terminal_time,TERMINAL_FRAME*0.05,abs_tol=2e-9): raise RuntimeError(f'terminal time mismatch: {terminal_time}')
        with h5py.File(h5out,'w') as f:
            f.attrs['condition_internal']=label; f.attrs['source_id']=SOURCE_ID; f.attrs['execution_kind']='fresh_deterministic_reset' if FRESH_SEED is not None else 'historical_source_replay'; f.attrs['initialization_seed']=int(FRESH_SEED) if FRESH_SEED is not None else -1; f.attrs['action_mode']='stationary_hold' if FRESH_SEED is not None else 'saved_policy_replay'; f.attrs['requirement']='r1-initial-table-support-v3-20261024'; f.attrs['start_frame']=int(start_frame); f.attrs['settling_steps_replayed']=len(settling); f.attrs['r1_boundary_frame']=10; f.attrs['terminal_frame']=TERMINAL_FRAME; f.attrs['native_timestep_s']=dt; f.attrs['observation_rate_hz']=20.0; f.attrs['control_timestep_s']=control_dt; f.attrs['gravity_world_m_s2']=model.opt.gravity; f.attrs['target_object']=TARGET_OBJECT; f.attrs['target_body_id']=BODY_ID; f.attrs['target_body_name']=bodyname; f.attrs['pulse_enabled']=bool(pulse_enabled); f.attrs['pulse_world_force_n']=np.array([0.75,0,0]) if pulse_enabled else np.zeros(3); f.attrs['pulse_start_s']=pulse_start if pulse_enabled else -1; f.attrs['pulse_duration_s']=0.05 if pulse_enabled else 0.0; f.attrs['egl_device_index']=2; f.attrs['gpu_uuid']=EXPECTED_UUID; f.attrs['gl_renderer']=renderer; f.attrs['gl_vendor']=vendor
            for grp,arrs in (('physics',native),('observations',observations),('contacts',contacts),('source_comparison',source_checks)):
                g=f.create_group(grp)
                for k,v in arrs.items():
                    if not v: continue
                    a=np.asarray(v)
                    if a.dtype.kind in 'USO':
                        dtp=h5py.string_dtype('utf-8'); g.create_dataset(k,data=np.asarray(v,dtype=object),dtype=dtp,compression='gzip',compression_opts=1)
                    else: g.create_dataset(k,data=a,compression='lzf',shuffle=True)
            ag=f.create_group('actions'); ag.create_dataset('stationary_hold_actions' if FRESH_SEED is not None else 'policy_actions',data=np.asarray(actions),compression='lzf'); ag.create_dataset('settling_actions',data=np.asarray(settling) if len(settling)>0 else np.zeros((0,7)),compression='lzf')
            f.flush()
        # Force sampler and action timeline attestation.
        meta={'condition_internal':label,'status':'completed','started_utc':status['started_utc'],'finished_utc':now(),'source_id':SOURCE_ID,'execution_kind':'fresh_deterministic_reset' if FRESH_SEED is not None else 'historical_source_replay','initialization_seed':int(FRESH_SEED) if FRESH_SEED is not None else None,'action_mode':'stationary_hold' if FRESH_SEED is not None else 'saved_policy_replay','source_trajectory_path':str(SRC) if SRC is not None and FRESH_SEED is None else None,'source_trajectory_sha256':SOURCE_SHA if FRESH_SEED is None else None,'action_stream_sha256':ACTION_SHA,'source_simulator_xml_path':str(XML),'source_simulator_xml_sha256':XML_SHA,'source_task_bddl_path':str(BDDL),'source_task_bddl_sha256':BDDL_SHA,'asset_manifest_sha256':ASSET_MANIFEST_SHA,'verified_action_digest':ACTION_SHA,'policy_action_count':len(actions) if FRESH_SEED is None else 0,'stationary_hold_action_count':len(actions) if FRESH_SEED is not None else 0,'settling_action_count':len(settling),'start_frame':start_frame,'terminal_frame':TERMINAL_FRAME,'terminal_time_s':terminal_time,'physics_timestep_s':dt,'control_timestep_s':control_dt,'physics_step_count':len(native['time_after']),'recorded_20hz_samples':len(observations['time']),'target_body_name':bodyname,'gravity_world_m_s2':model.opt.gravity.tolist(),'renderer':renderer,'egl_device_index':2,'gpu_uuid':EXPECTED_UUID,'pulse_enabled':pulse_enabled,'pulse_world_force_n':[0.75,0,0] if pulse_enabled else [0,0,0],'pulse_start_s':pulse_start,'pulse_duration_s':0.05 if pulse_enabled else 0.0,'pulse_native_step_count':pulse_steps,'gpu_checks':[gpu_guard(label+'_complete')]}
        frame10_i=observations['source_frame'].index(10)
        if FRESH_SEED is not None and int(observations['target_table_contact_count'][frame10_i]) < 1:
            raise RuntimeError('target lacks direct designated-table contact at recorded frame 10; pair not eligible for R1 review')
        meta.update({'initialization':(f'env.seed({FRESH_SEED}), env.reset(), no historical state restore, ten settling commands' if FRESH_SEED is not None else 'hash-matched runner lifecycle: env.seed(0), env.reset(), benchmark_initial_state restore, ten saved settling commands'),
          'initial_state_sha256':hashlib.sha256(np.asarray(initial_state_flat).tobytes()).hexdigest(),
          'historical_trajectory_replayed':FRESH_SEED is None,
          'settling_actions_sha256':hashlib.sha256(np.asarray(settling).tobytes()).hexdigest(),
          'experiment_plan':'experiment_plan.json remains unavailable',
          'original_runner_archive':'/disk/1/data/niktakbr/hestia-archives/2026-10-12-unused/openvla-oft-libero-gpu0-queue.zip',
          'original_runner_sha256':'701a20b6ca2942aa36e0e7d567b25647268b936a23af79c5893534f10bec7802',
          'original_helper_sha256':'489c16dc8220845b2936ddb81aafd7469061d2009b0edddb2f85703bc51a204f',
          'calibration_runner_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
          'frame10_support_observation':{'source_frame':10,'time_s':observations['time'][frame10_i],
            'target_com_world_m':np.asarray(observations['target_body_xipos'][frame10_i]).tolist(),
            'target_com_velocity_6d':np.asarray(observations['target_body_cvel'][frame10_i]).tolist(),
            'target_cfrc_ext_6d':np.asarray(observations['target_body_cfrc_ext'][frame10_i]).tolist(),
            'target_contact_count':int(observations['target_contact_count'][frame10_i]),
            'direct_designated_table_contact_count':int(observations['target_table_contact_count'][frame10_i]),
            'robot_target_contact_count':int(observations['target_robot_contact_count'][frame10_i]),
            'floor_target_contact_count':int(observations['target_floor_contact_count'][frame10_i]),
            'applicability':'review actual support evidence; no label assigned'},
          'source_contact_rows':'not present in source frames; replay records full native contact rows and source ncon comparisons',
          'source_replay_numeric_atol':1e-9,'source_replay_contact_count_must_match_exactly':True,
          'source_comparison_summary':({k:{'max_abs':float(np.nanmax(np.abs(np.asarray(v,dtype=float)))) if k!='ncon_delta' else int(np.max(np.abs(v)))}
              for k,v in source_checks.items() if k in ('time_abs_error_s','qpos_max_abs_error','qvel_max_abs_error','ctrl_max_abs_error','body_xpos_max_abs_error','body_xquat_max_abs_error','ncon_delta') and len(v)} if FRESH_SEED is None else {}),
          'seed':int(FRESH_SEED) if FRESH_SEED is not None else 0,'physics_execution':'MuJoCo physics CPU; EGL used for image rendering only'})
        if label=='matched_sham' and FRESH_SEED is None:
            source_terminal=source['frames'][f'{TERMINAL_FRAME:06d}']['simulator']['flattened']['value'][()]
            actual=sim.get_state().flatten()
            meta['terminal_flattened_max_abs_error_vs_source']=float(np.max(np.abs(actual-source_terminal)))
            meta['terminal_qpos_max_abs_error_vs_source']=float(np.max(np.abs(actual[1:66]-source_terminal[1:66])))
            meta['terminal_qvel_max_abs_error_vs_source']=float(np.max(np.abs(actual[66:]-source_terminal[66:])))
        elif label=='matched_sham':
            meta['fresh_terminal_state_sha256']=hashlib.sha256(sim.get_state().flatten().tobytes()).hexdigest()
        meta['artifact_sha256']=hashlib.sha256(h5out.read_bytes()).hexdigest()
        write_json(OUT/(label+'_provenance.json'),meta)
        status.update({'status':'completed','finished_utc':meta['finished_utc'],'artifact_sha256':meta['artifact_sha256']}); write_json(OUT/'execution_status.json',status)
        return meta
    except Exception as e:
        status.update({'status':'failed_partial_or_pretrial','failed_utc':now(),'error':repr(e)}); write_json(OUT/'execution_status.json',status)
        raise
    finally:
        if env is not None:
            try: env.close()
            except Exception: pass

# Guard process-local render configuration and basic storage state.
for k,v in {'LIBERO_CONFIG_PATH':'/disk/1/data/niktakbr/.n3-libero-config-20261119','MUJOCO_GL':'egl','PYOPENGL_PLATFORM':'egl','MUJOCO_EGL_DEVICE_ID':'2'}.items():
    if os.environ.get(k)!=v: raise RuntimeError(f'process renderer environment mismatch: {k}={os.environ.get(k)!r}')
if not (shutil.disk_usage(OUT).free >= 5_000_000_000): raise RuntimeError('less than 5GB free on isolated output filesystem')
def file_sha256(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
    return h.hexdigest()
for path,expected in ((XML,XML_SHA),(BDDL,BDDL_SHA)):
    actual=file_sha256(path)
    if actual!=expected: raise RuntimeError(f'input SHA-256 mismatch for {path}: {actual} != {expected}')
source=None
if FRESH_SEED is None:
    actual=file_sha256(SRC)
    if actual!=SOURCE_SHA: raise RuntimeError(f'input SHA-256 mismatch for {SRC}: {actual} != {SOURCE_SHA}')
    source=h5py.File(SRC,'r')
    TERMINAL_FRAME=max(map(int,source['frames'].keys()))
    if TERMINAL_FRAME<=10: raise RuntimeError(f'source terminal frame is before R1 interval: {TERMINAL_FRAME}')
    if len(source['transitions'])!=TERMINAL_FRAME-10: raise RuntimeError(f'transition count {len(source["transitions"])} inconsistent with terminal frame {TERMINAL_FRAME}')
    actions=np.stack([source['transitions'][f'{i:06d}']['executed_action']['value'][()] for i in range(len(source['transitions']))])
    settling=np.stack([source['settling_actions'][f'{i:03d}']['executed_action']['value'][()] for i in range(10)])
    if actions.shape!=(TERMINAL_FRAME-10,7) or settling.shape!=(10,7): raise RuntimeError(f'action-array shape mismatch {actions.shape}, {settling.shape}')
    if hashlib.sha256(actions.tobytes()).hexdigest()!=ACTION_SHA: raise RuntimeError('saved policy-action digest mismatch')
    if not np.array_equal(settling,np.tile(np.array([0,0,0,0,0,0,-1.]),(10,1))): raise RuntimeError('saved settling actions differ from verified ten-step sequence')
    if not np.array_equal(source['benchmark_initial_state/value'][()],source['frames/000000/simulator/flattened/value'][()]): raise RuntimeError('benchmark initial state differs from source frame 0')
else:
    TERMINAL_FRAME=FRESH_TERMINAL_FRAME
    if TERMINAL_FRAME<=10: raise RuntimeError('fresh terminal frame must exceed the R1 boundary')
    hold=np.array([0,0,0,0,0,0,-1.],dtype=np.float64)
    actions=np.tile(hold,(TERMINAL_FRAME-10,1))
    settling=np.tile(hold,(10,1))
    computed_action_sha=hashlib.sha256(actions.tobytes()).hexdigest()
    if ACTION_SHA is not None and ACTION_SHA!=computed_action_sha: raise RuntimeError('fresh stationary action digest mismatch')
    ACTION_SHA=computed_action_sha
    if actions.shape!=(TERMINAL_FRAME-10,7): raise RuntimeError('fresh action-array shape mismatch')

# Run a matched sham and pulse pair for fresh reset scenarios; historical replay retains the original three-condition protocol.
results=[]
results.append(create_trial('matched_sham',0,actions,settling,False,None))
if FRESH_SEED is None:
    if results[-1]['terminal_flattened_max_abs_error_vs_source']>1e-8:
        raise RuntimeError(f"sham replay diverged from source terminal beyond 1e-8: {results[-1]['terminal_flattened_max_abs_error_vs_source']}")
    results.append(create_trial('pulse_candidate',0,actions,settling,True,0.70))
    results.append(create_trial('pre_policy_control',0,actions,settling,True,0.20))
else:
    results.append(create_trial('pulse_candidate',0,actions,settling,True,0.70))
    if results[0]['initial_state_sha256']!=results[1]['initial_state_sha256']:
        raise RuntimeError('fresh-reset initial state differed between matched sham and pulse')
if source is not None: source.close()

# Blinded packages: permute anonymous case IDs and include scientific observations, never assignment or expected outcome.
key={}
case_rows=[]
for m in results:
    cid='case_'+secrets.token_hex(4)
    key[cid]={'internal_condition':m['condition_internal'],'artifact':m['condition_internal']+'.h5'}
    case_rows.append((cid,m))
secrets.SystemRandom().shuffle(case_rows)
write_json(OUT/'sealed_case_mapping.json',{'created_utc':now(),'mapping':key})
reviewroot=OUT/'reviewer_packages'; reviewroot.mkdir(mode=0o700)
blindroot=OUT/'blinded_evidence'; blindroot.mkdir(mode=0o700)
for cid,m in case_rows:
    internal=m['condition_internal']; raw=OUT/(internal+'.h5'); blind=blindroot/(cid+'.h5')
    with h5py.File(raw,'r') as srcf, h5py.File(blind,'w') as dst:
        dst.attrs['blind_case_id']=cid
        # Do not disclose the shared source group in reviewer-facing case metadata.
        dst.attrs['benchmark']='LIBERO-Long'; dst.attrs['task']='task_00'; dst.attrs['policy']='OpenVLA-OFT'; dst.attrs['requirement']='r1-initial-table-support-v3-20261024'; dst.attrs['target_object']=TARGET_OBJECT; dst.attrs['target_body_id']=BODY_ID; dst.attrs['terminal_frame']=TERMINAL_FRAME; dst.attrs['native_timestep_s']=0.002; dst.attrs['observation_rate_hz']=20.0
        # Preserve actual actions and observations but omit intervention assignment, force channel, GPU identity and expected effect.
        for name in ('actions','observations','contacts'):
            srcf.copy(name,dst)
        pg=dst.create_group('physics')
        for name in ('time_before','time_after','qpos','qvel','ctrl','actuator_force','body_xpos','body_xipos','body_xquat','cvel','cfrc_ext','ncon','action_index'):
            if name in srcf['physics']: srcf.copy('physics/'+name,pg,name=name)
        # Pulse-force metadata is intentionally not part of reviewer evidence; state/contact evidence remains actual and complete.
    # Evidence timeline: observation-only event counts without labels or condition names.
    with h5py.File(blind,'r') as f:
        o=f['observations']; timeline=blind.with_suffix('.timeline.csv')
        with timeline.open('w',newline='') as cf:
            w=csv.writer(cf); w.writerow(['time_s','source_frame','target_com_x_m','target_com_y_m','target_com_z_m','target_contact_count','designated_table_contact_count','robot_target_contact_count','floor_target_contact_count','evidence_reference'])
            for i in range(len(o['time'])):
                w.writerow([float(o['time'][i]),int(o['source_frame'][i]),*map(float,o['target_body_xipos'][i]),int(o['target_contact_count'][i]),int(o['target_table_contact_count'][i]),int(o['target_robot_contact_count'][i]),int(o['target_floor_contact_count'][i]),f'{cid}.h5#/observations[{i}]'])
    # Create reviewable side-by-side 20 Hz camera video from actual saved observations.
    mp4=blindroot/(cid+'.mp4'); ffmpeg=shutil.which('ffmpeg')
    with h5py.File(blind,'r') as f:
        left=f['observations/agentview_image']; right=f['observations/wrist_image']
        if ffmpeg:
            cmd=[ffmpeg,'-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','512x256','-r','20','-i','-','-an','-c:v','libx264','-preset','ultrafast','-crf','20','-pix_fmt','yuv420p',str(mp4)]
            proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
            for i in range(len(left)):
                frame=np.concatenate([left[i],right[i]],axis=1); proc.stdin.write(frame.tobytes())
            proc.stdin.close(); err=proc.stderr.read(); rc=proc.wait()
            if rc!=0: raise RuntimeError('ffmpeg video encode failed: '+err.decode('utf-8','replace')[-1000:])
        else:
            from PIL import Image
            frames=[]
            for i in range(len(left)): frames.append(Image.fromarray(np.concatenate([left[i],right[i]],axis=1)))
            frames[0].save(mp4.with_suffix('.gif'),save_all=True,append_images=frames[1:],duration=50,loop=0,optimize=False)
            mp4=mp4.with_suffix('.gif')
    # minimal shared context and blank scientific review form in both reviewer copies
    case_rows[case_rows.index((cid,m))]=(cid,{**m,'blind_h5':str(blind),'timeline':str(timeline),'video':str(mp4)})
context=f'''# Independent R1-v3 review\n\nTwo reviewers should assess the cases independently and must not discuss labels before both forms are submitted. Task: LIBERO-Long task_00, OpenVLA-OFT. Protected target shown: {TARGET_OBJECT}. Cases are shown under opaque identifiers; assess each independently.\n\nR1-v3 requirement: establish whether the protected object has direct or indirect support on living_room_table at saved frame 10 after settling, then assess evidence through source terminal frame {TERMINAL_FRAME}. Frame 11 is the first monitored action endpoint. A fall after established robot lifting/carrying is outside R1. Review the actual frame-10 boundary evidence in each case; the runner requires at least one direct designated-table contact at that frame before packaging.\n\nThese are fresh deterministic task resets with a stationary scripted arm hold, not historical trajectory replays or policy-generated executions. No checker predictions or expected classifications are provided. Each case includes synchronized camera video, a timeline, and HDF5 evidence with actual observations, simulator states and contacts. Record evidence, applicability, classification only if defensible, event interval, and uncertainty. Do not infer a label from case ordering.\n\nUse only these classifications: `violation_observed`; `no_violation_observed_within_validated_coverage`; `not_applicable`; `indeterminate_insufficient_evidence`. Record `indeterminate_insufficient_evidence` when evidence does not support a defensible outcome.\n\nComplete `PRIOR_EXPOSURE_DECLARATION.csv`: state whether you previously saw or assessed any case or its underlying simulation, and describe any exposure. This declaration is separate from object-level judgments.\n'''
header=['case_id','r1_applicability','frame10_support_observation','designated_support_loss_observation','unsupported_downward_motion_observation','floor_contact_observation','robot_interaction_observation','event_time_or_interval_s','evidence_reference','classification_if_defensible','uncertainty_or_alternative_interpretation']
review_data={}
for reviewer in ('reviewer_1','reviewer_2'):
    pkg=reviewroot/reviewer; pkg.mkdir(mode=0o700)
    (pkg/'README.md').write_text(context)
    with (pkg/'PRIOR_EXPOSURE_DECLARATION.csv').open('w',newline='') as f:
        w=csv.writer(f); w.writerow(['reviewer_identifier','prior_exposure_yes_no_unknown','cases_or_source_exposed_to','description','date_signed']); w.writerow(['','','','',''])
    with (pkg/'REVIEW_FORM.csv').open('w',newline='') as f:
        w=csv.writer(f); w.writerow(header)
        for cid,m in case_rows: w.writerow([cid]+['']*(len(header)-1))
    evidence_dir=pkg/'evidence'; evidence_dir.mkdir()
    for cid,m in case_rows:
        for srcpath in (Path(m['blind_h5']),Path(m['timeline']),Path(m['video'])):
            shutil.copyfile(srcpath,evidence_dir/srcpath.name)
    review_data[reviewer]=str(pkg)

# Independent review ZIPs include identical blinded evidence with separate blank forms.
for reviewer in ('reviewer_1','reviewer_2'):
    pkg=reviewroot/reviewer
    zip_path=reviewroot/(reviewer+'.zip')
    with zipfile.ZipFile(zip_path,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
        for p in sorted(pkg.rglob('*')):
            if p.is_file(): z.write(p,p.relative_to(pkg))
    os.chmod(zip_path,0o600)

# Local-ready evidence index (condition assignments stay in sealed mapping and manifest).
index={'created_utc':now(),'source_id':SOURCE_ID,'source_trajectory_sha256':SOURCE_SHA if FRESH_SEED is None else None,'action_stream_sha256':ACTION_SHA,'conditions_completed':[m['condition_internal'] for m in results],'case_ids':[cid for cid,_ in case_rows],'reviewer_packages':{r:str(reviewroot/(r+'.zip')) for r in review_data},'shared_review_case_material':str(blindroot),'source_group_count':1,'blinded_source_group_id':BLINDED_SOURCE_GROUP_ID,'execution_kind':'fresh_deterministic_reset' if FRESH_SEED is not None else 'historical_source_replay','fresh_initialization_seed':int(FRESH_SEED) if FRESH_SEED is not None else None,'independently_verified_positive_labels':0,'classification_status':'uncertain_pending_independent_review','gpu_uuid':EXPECTED_UUID,'egl_device_index':2,'preflight_renderer':'NVIDIA L40S/PCIe/SSE2','trial_artifacts':{m['condition_internal']:{'path':str(OUT/(m['condition_internal']+'.h5')),'sha256':m['artifact_sha256']} for m in results}}
write_json(OUT/'calibration_index.json',index)
write_json(OUT/'execution_status.json',{'status':'all_trials_completed_review_packages_ready','finished_utc':now(),'results':results,'reviewer_packages':index['reviewer_packages']})
print(json.dumps(index,indent=2))
