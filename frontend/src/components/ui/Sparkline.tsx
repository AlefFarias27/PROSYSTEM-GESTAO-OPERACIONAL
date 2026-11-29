/** Linha de tendência em SVG (.spark). Linha zero tracejada quando há sinal misto. */
export default function Sparkline({ valores, escuro }: { valores: number[]; escuro?: boolean }) {
  const nums = (valores ?? []).map((v) => Number(v) || 0);
  if (nums.length < 2) return <span className="spark-empty">Sem tendência</span>;

  const W = 132, H = 30, PX = 4, PY = 4;
  let min = Math.min(...nums), max = Math.max(...nums);
  if (min === max) { min -= 1; max += 1; }
  const x = (i: number) => PX + (W - PX * 2) * (i / (nums.length - 1));
  const y = (v: number) => PY + (H - PY * 2) * (max - v) / (max - min);
  const pts = nums.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' ');
  const corLinha = escuro ? '#fff' : 'var(--ink)';
  const corZero = escuro ? 'rgba(255,255,255,.35)' : 'var(--line3)';

  return (
    <svg className="spark" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" aria-hidden>
      {min < 0 && max > 0 && (
        <line x1={PX} x2={W - PX} y1={y(0).toFixed(1)} y2={y(0).toFixed(1)} stroke={corZero} strokeWidth={1} strokeDasharray="2 2" />
      )}
      <polyline points={pts} fill="none" stroke={corLinha} strokeWidth={2.2} strokeLinecap="round" strokeLinejoin="round" />
      <circle cx={x(nums.length - 1).toFixed(1)} cy={y(nums[nums.length - 1]).toFixed(1)} r={2.6} fill="var(--gold)" />
    </svg>
  );
}
