import type { RadarScores } from '../types'
import {
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  Radar as ReRadar,
  ResponsiveContainer,
  RadarChart as ReRadarChart,
} from 'recharts'

interface RadarChartProps {
  scores: RadarScores
}

const LABELS: Record<keyof RadarScores, string> = {
  vocabulary: 'Словарь',
  grammar: 'Грамматика',
  fluency: 'Беглость',
  comprehension: 'Понимание',
}

export function RadarChart({ scores }: RadarChartProps) {
  const data = Object.entries(scores).map(([key, value]) => ({
    skill: LABELS[key as keyof RadarScores],
    value,
    fullMark: 100,
  }))

  return (
    <div className="radar">
      <ResponsiveContainer width="100%" height={260}>
        <ReRadarChart cx="50%" cy="50%" outerRadius="70%" data={data}>
          <PolarGrid stroke="var(--surface-hover)" />
          <PolarAngleAxis
            dataKey="skill"
            tick={{ fill: 'var(--text-muted)', fontSize: 12 }}
          />
          <PolarRadiusAxis
            angle={30}
            domain={[0, 100]}
            tickCount={6}
            tick={{ fill: 'var(--text-muted)', fontSize: 10 }}
            stroke="var(--surface-hover)"
          />
          <ReRadar
            name="Балл"
            dataKey="value"
            stroke="var(--primary)"
            fill="var(--primary)"
            fillOpacity={0.25}
          />
        </ReRadarChart>
      </ResponsiveContainer>
    </div>
  )
}