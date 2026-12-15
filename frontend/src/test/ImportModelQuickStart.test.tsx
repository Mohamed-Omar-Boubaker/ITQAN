import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import ImportModelPage from '@/features/import-model/ImportModelPage'

const mocks = vi.hoisted(() => ({ preview: vi.fn(), download: vi.fn(), importLocal: vi.fn() }))

vi.mock('@/services/huggingface.service', () => ({
  previewHubDownload: mocks.preview,
  downloadHubModel: mocks.download,
}))
vi.mock('@/services/models.service', () => ({ importLocalModel: mocks.importLocal }))

describe('ImportModelPage quick start', () => {
  beforeEach(() => {
    mocks.preview.mockReset().mockResolvedValue({
      repo_id: 'ggml-org/Qwen3-0.6B-GGUF', requested_revision: 'main', commit_sha: 'a'.repeat(40),
      license: 'apache-2.0', gated: false, private: false, kind: 'gguf',
      files: [{ name: 'Qwen3-0.6B-f16.gguf', size: 1_500_000_000 }], total_bytes: 1_500_000_000,
      free_bytes: 20_000_000_000, fits_on_disk: true, requires_internet: true, warnings: [],
    })
    mocks.download.mockReset()
    mocks.importLocal.mockReset()
  })

  it('previews only the selected small F16 GGUF and shows its exact size before consent', async () => {
    const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } })
    render(<QueryClientProvider client={client}><MemoryRouter><ImportModelPage /></MemoryRouter></QueryClientProvider>)

    await userEvent.click(screen.getByRole('button', { name: 'Preview small test model' }))

    await waitFor(() => expect(mocks.preview).toHaveBeenCalled())
    expect(mocks.preview.mock.calls[0]![0]).toEqual({
      repoId: 'ggml-org/Qwen3-0.6B-GGUF', revision: 'main', files: ['Qwen3-0.6B-f16.gguf'],
    })
    expect(await screen.findByText(/Download review/)).toBeInTheDocument()
    expect(screen.getAllByText(/1\.4 GiB/).length).toBeGreaterThanOrEqual(1)
    expect(mocks.download).not.toHaveBeenCalled()
  })
})
