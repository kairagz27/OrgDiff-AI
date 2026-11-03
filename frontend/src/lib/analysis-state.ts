import type { Job } from '../types'

/** Input edits advance project.updated_at without rewriting the historical job. */
export function hasCurrentAnalysis(job: Job | null | undefined, projectUpdatedAt: string | undefined, snapshotsReady: boolean): boolean {
  return Boolean(snapshotsReady && projectUpdatedAt && job?.kind === 'analyze' && job.status === 'completed' &&
    Date.parse(job.updated_at) >= Date.parse(projectUpdatedAt))
}
