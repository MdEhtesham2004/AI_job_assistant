import { z } from 'zod'

const searchFields = {
  keywords: z
    .string()
    .trim()
    .min(2, 'Enter at least 2 characters.')
    .max(200, 'At most 200 characters.'),
  location: z.string().trim().max(100, 'At most 100 characters.'),
  remote_only: z.boolean(),
  country: z
    .string()
    .trim()
    .regex(/^[a-zA-Z]{2}$/, 'Use a 2-letter country code, e.g. in, us, gb.'),
}

export const searchSchema = z.object({
  ...searchFields,
  date_posted: z.string(),
  num_pages: z.number().int().min(1).max(3),
  employment_types: z.array(z.string()),
})

// JSearch's job types; none ticked = any type.
export const EMPLOYMENT_TYPES = [
  { value: 'FULLTIME', label: 'Full-time' },
  { value: 'PARTTIME', label: 'Part-time' },
  { value: 'CONTRACTOR', label: 'Freelance / contract' },
  { value: 'INTERN', label: 'Internship' },
]

export const savedSearchSchema = z
  .object({
    name: z.string().trim().min(1, 'Give the search a name.').max(100, 'At most 100 characters.'),
    ...searchFields,
    schedule: z.string(),
    // Custom schedule builder; `cron` = the advanced raw field (custom_cron).
    custom_repeat: z.enum(['daily', 'weekdays', 'days', 'hours', 'cron']),
    custom_time: z.string(),
    custom_days: z.array(z.string()),
    custom_hours: z.coerce.number().int(),
    custom_cron: z.string().trim(),
    kind: z.enum(['jobs', 'linkedin']),
    posted_limit: z.enum(['24h', 'week', 'month']),
    max_posts: z.coerce
      .number()
      .int()
      .min(5, 'At least 5 posts.')
      .max(200, 'At most 200 posts.')
      .multipleOf(5, 'Choose a multiple of 5.'),
  })
  .superRefine((values, ctx) => {
    if (values.schedule !== 'custom') return
    const issue = (path, message) => ctx.addIssue({ code: 'custom', path: [path], message })
    if (values.custom_repeat === 'days' && values.custom_days.length === 0) {
      issue('custom_days', 'Choose at least one day.')
    }
    if (['daily', 'weekdays', 'days'].includes(values.custom_repeat) && !values.custom_time) {
      issue('custom_time', 'Choose a time.')
    }
    if (values.custom_repeat === 'cron' && !values.custom_cron) {
      issue('custom_cron', 'Enter a cron expression.')
    }
  })

/** Form values → API body (empty strings become null). */
export function toSearchBody(values) {
  return {
    keywords: values.keywords,
    location: values.location || null,
    // JSearch returns no jobs when its experience filter is set, so the form no longer offers it.
    experience: null,
    remote_only: values.remote_only,
    country: values.country.toLowerCase(),
  }
}
