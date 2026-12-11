import marimo

__generated_with = "0.26.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import polars as pl
    import numpy as np
    import matplotlib.pyplot as plt
    import marimo as mo
    import subprocess
    import json
    from matplotlib.colors import LinearSegmentedColormap
    from datetime import datetime, timedelta
    from dataclasses import asdict, dataclass
    from typing import Literal
    from pathlib import Path

    plt.rc('font', family=[
        'Helvetica',
        'Times New Roman', 
        'Hiragino Mincho ProN',
        'Noto Sans CJK JP',
    ])
    plt.rc('mathtext', fontset='stixsans')
    return (
        Literal,
        asdict,
        dataclass,
        datetime,
        json,
        mo,
        pl,
        subprocess,
        timedelta,
    )


@app.cell
def _(datetime, mo):
    result_dir = mo.ui.text(value='./result', label='Result Dir', disabled=True)
    run_name = mo.ui.text(value=f'{datetime.now().strftime('%Y%m%d')}', label='Run Name')
    output_name = mo.ui.text(value='iperf.csv', label='Output File')

    mo.vstack([
        mo.md('**保存先**'),
        mo.hstack([result_dir, run_name, output_name], justify='start'),
    ])
    return output_name, result_dir, run_name


@app.cell
def _(mo):
    ip = mo.ui.text(value='172.17.9.200', label='IP')
    protocol = mo.ui.dropdown(['TCP', 'UDP'], value='TCP', label='プロトコル')
    link = mo.ui.dropdown(['DL', 'UL'], value='DL', label='方向')

    duration = mo.ui.number(value=10, start=1, step=1, label='測定秒数 [s]')
    omit = mo.ui.number(value=0, start=0, step=1, label='冒頭の除外秒数 [s]')

    parallel = mo.ui.number(value=8, start=1, step=1, label='並列ストリーム数')
    window = mo.ui.text(value='', placeholder='指定なし', label='ソケットバッファ')

    mo.vstack([
        mo.md('**測定条件**'),
        mo.hstack([ip, protocol, link], justify='start'),
        mo.hstack([duration, omit], justify='start'),
        mo.hstack([parallel, window], justify='start'),
    ])
    return duration, ip, link, omit, parallel, protocol, window


@app.cell
def _(mo, protocol):
    is_tcp = protocol.value == 'TCP'

    bitrate = mo.ui.text(value='150M', label='ビットレート/ストリーム', disabled=is_tcp)
    length = mo.ui.number(value=1300, start=1, step=1, label='データグラム長', disabled=is_tcp)

    mo.vstack([
        mo.md('**UDP用のオプション**' + ('（TCPでは使用できません）' if is_tcp else '')),
        mo.hstack([bitrate, length], justify='start'),
    ])
    return bitrate, is_tcp, length


@app.cell
def _(mo):
    x = mo.ui.number(value=0, step=1, label='X [m]')
    y = mo.ui.number(value=0, step=1, label='Y [m]')
    z = mo.ui.number(value=0, step=1, label='Z [m]')

    mo.vstack([
        mo.md('**測定地点**'),
        mo.hstack([x, y, z], justify='start')
    ])
    return x, y, z


@app.cell
def _(mo):
    run = mo.ui.run_button(label='測定')
    mo.vstack([run])
    return (run,)


@app.cell
def _(Literal, asdict, dataclass):
    @dataclass(frozen=True)
    class Config:
        ip: str
        protocol: Literal['TCP', 'UDP'] = 'TCP'
        direction: Literal['DL', 'UL'] = 'DL'
        duration: int = 10
        omit: int = 2
        times: int = 1
        parallel: int = 8
        window: str | None = None
        bitrate: str | None = None
        length: int | None = None

        @property
        def is_udp(self) -> bool:
            return self.protocol == 'UDP'

        @property
        def timeout(self) -> int:
            return self.omit + self.duration + 30

        @property
        def tag(self) -> str:
            return f'{self.protocol}_{self.direction}'

        def generate_iperf_cmd(self) -> list[str]:
            cmd = [
                'iperf3',
                '-c', self.ip,
                '-t', str(self.duration),
                '-O', str(self.omit),
                '-P', str(self.parallel),
                '--get-server-output', '-J',
            ]
            if self.direction == 'DL':
                cmd += ['-R']
            if self.window:
                cmd += ['-w', self.window]
            if self.is_udp:
                cmd += ['-u', '-b', self.bitrate, '-l', str(self.length)]
            return cmd

        def record(self) -> dict:
            return asdict(self)

    return (Config,)


@app.cell
def _(
    Config,
    bitrate,
    duration,
    ip,
    is_tcp,
    length,
    link,
    mo,
    omit,
    output_name,
    parallel,
    pl,
    protocol,
    result_dir,
    run_name,
    window,
):
    cfg = Config(
        ip=ip.value,
        protocol=protocol.value,
        direction=link.value,
        duration=int(duration.value),
        omit=int(omit.value),
        parallel=int(parallel.value),
        window=window.value,
        bitrate=None if is_tcp else bitrate.value,
        length=None if is_tcp else int(length.value),
    )

    SCHEMA = {
        'time': pl.Datetime('ms'),
        'x': pl.Float64,
        'y': pl.Float64,
        'z': pl.Float64,
        'ip': pl.String,
        'protocol': pl.String,
        'direction': pl.String,
        'duration': pl.Int64, 
        'omit': pl.Int64,
        'parallel': pl.Int64,
        'window': pl.String, 
        'bitrate': pl.String, 
        'length': pl.Int64,
        'throughput_mbps': pl.Float64,
        'retransmits': pl.Int64, 
        'rtt_ms': pl.Float64,
        'jitter_ms': pl.Float64, 
        'lost_packets': pl.Int64,
        'packets': pl.Int64, 
        'lost_percent': pl.Float64,
        'file': pl.String,
    }

    def valid(ivs):
        return [iv for iv in ivs if not iv['sum'].get('omitted')]

    out_dir = mo.notebook_dir() / result_dir.value / run_name.value
    out_dir.mkdir(parents=True, exist_ok=True)
    output_path = out_dir / output_name.value

    # 測定コマンドを表示
    # mo.md(f'`{" ".join(cfg.generate_iperf_cmd())}`')
    return SCHEMA, cfg, out_dir, output_path, valid


@app.cell
def _(
    SCHEMA,
    cfg,
    datetime,
    json,
    mo,
    out_dir,
    output_path,
    pl,
    run,
    subprocess,
    timedelta,
    valid,
    x,
    y,
    z,
):
    mo.stop(not run.value, mo.md('測定条件等を確認して「測定」を押してください'))

    with mo.status.spinner(title='測定中…', subtitle=f'{cfg.duration+1}秒ほどかかります'):
        out = subprocess.run(
            cfg.generate_iperf_cmd(),
            capture_output=True,
            text=True,
            timeout=cfg.timeout
        )

    json_path = out_dir / f'{datetime.now():%H%M%S}.json'
    json_path.write_text(out.stdout)

    result = json.loads(out.stdout)
    mo.stop('error' in result, mo.md(f"**エラー**: {result.get('error')}"))

    start = datetime.fromtimestamp(result['start']['timestamp']['timesecs'])

    server = result['server_output_json']
    sender, receiver = (server, result) if cfg.direction == 'DL' else (result, server)

    rows = []
    for s_iv, r_iv in zip(
        valid(sender['intervals']),
        valid(receiver['intervals'])
    ):
        row = {
            'time': start + timedelta(seconds=r_iv['sum']['start']),
            'x': x.value,
            'y': y.value,
            'z': z.value,
            'throughput_mbps': r_iv['sum']['bits_per_second'] / 1e6,
        }

        if cfg.protocol == 'TCP':
            rtts = [st['rtt'] for st in s_iv['streams'] if 'rtt' in st]
            row['retransmits'] = s_iv['sum'].get('retransmits')
            row['rtt_ms'] = sum(rtts) / len(rtts) / 1000 if rtts else None
        else:
            r = r_iv['sum']
            row['jitter_ms'] = r.get('jitter_ms')
            row['lost_packets'] = r.get('lost_packets')
            row['lost_percent'] = r.get('lost_percent')

        row['protocol'] = cfg.protocol
        row['direction'] = cfg.direction
        row.update(cfg.record())
        row['file'] = json_path.name

        rows.append(row)

    df = pl.DataFrame(rows, schema=SCHEMA)

    with open(output_path, 'a') as f:
        df.write_csv(f, include_header=f.tell() == 0)

    df


@app.cell
def _(mo):
    gflex_path = mo.ui.text(value='gflex.csv', label='Gflex Output File')

    mo.vstack([
        mo.md('**Gflexの結果とマージ**'),
        mo.hstack([gflex_path], justify='start'),
    ])
    return (gflex_path,)


@app.cell
def _(mo):
    merge = mo.ui.run_button(label='マージ')
    mo.vstack([merge])
    return (merge,)


@app.cell
def _(gflex_path, merge, mo, out_dir, output_path, pl):
    mo.stop(not merge.value)

    lf = (
        pl.scan_csv(out_dir / gflex_path.value, infer_schema_length=10000)
        .with_columns(
            (pl.col('System Date') + ' ' + pl.col('System Time')).str.strptime(pl.Datetime('ms'), '%m/%d/%Y %H:%M:%S:%3f').alias('time'),
        )
        .sort('time')
    )

    schema = lf.collect_schema()
    ids = [
        c for c in ['ESN', 'Cell ID', 'Loop Count', 'Beam Index', 'Half Frame Number', 'PCI Count', 'Status']
        if c in schema
    ]
    nums = [
        c for c, t in schema.items()
        if t.is_numeric() and c not in ids
    ]
    db_cols = [
        c for c in nums 
        if c.endswith(('_RP', '_RQ', '_CINR', 'RSSI', 'RSSI2'))
    ]
    lin_cols = [
        c for c in nums 
        if c not in db_cols
    ]
    others = [
        c for c in schema 
        if c not in nums and c != 'time'
    ]

    df_gflex = (
        lf
        .group_by_dynamic('time', every='1s').agg(
            *[(10 * (10 ** (pl.col(c) / 10)).mean().log10()).alias(c) for c in db_cols],
            pl.col(lin_cols).mean(),
            pl.col(others).first(),
        )
        .collect()
    )

    df_result = (
        pl.scan_csv(output_path, schema_overrides={'time': pl.String})
        .with_columns(
            pl.col('time').str.to_datetime('%Y-%m-%dT%H:%M:%S%.f', time_unit='ms').dt.truncate('1s')
        )
        .collect()
        .join(df_gflex, on='time', how='left')
    )

    df_result.write_csv(out_dir / 'result.csv')
    df_result


@app.cell
def _():
    return


if __name__ == "__main__":
    app.run()
