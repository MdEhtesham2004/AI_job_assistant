import { describe, expect, it } from 'vitest'

import { buildCron, describeSchedule, parseCron } from './api'

describe('schedule builder', () => {
  it.each([
    [{ repeat: 'daily', time: '09:00', days: [], hours: 4 }, '0 9 * * *'],
    [{ repeat: 'weekdays', time: '08:30', days: [], hours: 4 }, '30 8 * * 1-5'],
    [{ repeat: 'days', time: '10:00', days: ['4', '1'], hours: 4 }, '0 10 * * 1,4'],
    [{ repeat: 'hours', time: '09:00', days: [], hours: 6 }, '0 */6 * * *'],
  ])('builds %o as %s and reads it back', (choice, cron) => {
    expect(buildCron(choice)).toBe(cron)
    const parsed = parseCron(cron)
    expect(parsed.repeat).toBe(choice.repeat)
    expect(buildCron(parsed)).toBe(cron)
  })

  it('leaves crons it cannot show to the advanced field', () => {
    expect(parseCron('0 8,18 * * *')).toBeNull()
    expect(parseCron('*/15 * * * *')).toBeNull()
    expect(parseCron('0 */5 * * *')).toBeNull() // not an offered step
  })

  it('describes schedules in plain words', () => {
    expect(describeSchedule('0 9 * * 1-5')).toBe('Weekdays at 09:00') // a preset
    expect(describeSchedule('30 7 * * 1,4')).toBe('Mon, Thu at 07:30')
    expect(describeSchedule('0 */3 * * *')).toBe('Every 3 hours')
    expect(describeSchedule('0 8,18 * * 6')).toBe('Custom: 0 8,18 * * 6')
  })
})
