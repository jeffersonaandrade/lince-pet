import { test, expect } from '@playwright/test'

test('prestador configura área domiciliar sem usar endereço residencial e publica somente a área', async ({ page }) => {
  const perfil = {
    id: 'prestador-e2e',
    tipo_servico: { id: 'tipo-e2e', slug: 'tosador', nome: 'Tosador', descricao: null, modalidade: 'duracao' },
    onboarding_step: 1,
    onboarding_complete: true,
    cpf: null,
    cnpj: null,
    bio: 'Atendimento profissional para cães e gatos.',
    foto_url: null,
    atende_domicilio: true,
    atende_local_proprio: false,
    raio_km: null,
    deslocamento_min: 40,
    area_atendimento: { cidade: null, estado: null, bairro: null },
    horarios: {},
    subscription_plan_code: 'free',
    // Simula um perfil legado: a UI não pode reaproveitar estes dados como área.
    endereco: { cep: '50000000', rua: 'Rua residencial privada', numero: '123', bairro: 'Bairro residencial', cidade: 'Recife', estado: 'PE' },
    servicos: [],
  }
  const payloads: Record<string, unknown>[] = []
  let salvo = false

  await page.route('**/api/**', async route => {
    const req = route.request()
    const path = new URL(req.url()).pathname
    if (path === '/api/auth/me') return route.fulfill({ json: { user: { id: 'u-e2e', nome: 'Profissional', userType: 'prestador' } } })
    if (path === '/api/prestadores/perfil' && req.method() === 'GET') {
      if (salvo) Object.assign(perfil, {
        area_atendimento: { cidade: 'Recife', estado: 'PE', bairro: 'Boa Viagem' },
        raio_km: 12,
        endereco: { cep: null, rua: null, numero: null, bairro: null, cidade: null, estado: null },
      })
      return route.fulfill({ json: { data: perfil } })
    }
    if (path === '/api/prestadores/onboarding/passo1' && req.method() === 'POST') {
      payloads.push(req.postDataJSON() as Record<string, unknown>)
      salvo = true
      return route.fulfill({ json: { success: true } })
    }
    if (path === '/api/prestadores/prestador-e2e' && req.method() === 'GET') {
      return route.fulfill({ json: { data: {
        id: 'prestador-e2e', nome: 'Profissional', foto_url: null, bio: perfil.bio,
        tipo_servico: perfil.tipo_servico, cidade: 'Recife', estado: 'PE', bairro: 'Boa Viagem',
        atende_domicilio: true, atende_local_proprio: false, raio_km: 12,
        area_atendimento: { cidade: 'Recife', estado: 'PE', bairro: 'Boa Viagem' },
        horarios: {}, servicos: [], preco_a_partir: null, nota_media: null, total_avaliacoes: 0,
      } } })
    }
    return route.fulfill({ json: { data: [] } })
  })

  await page.goto('/dashboard/prestador/perfil')
  await expect(page.getByRole('heading', { name: 'Meu perfil' })).toBeVisible()
  await expect(page.getByLabel('Cidade da área de atendimento')).toHaveValue('')
  await expect(page.getByLabel('UF da área de atendimento')).toHaveValue('')
  await expect(page.getByLabel('Bairro-base')).toHaveValue('')
  await expect(page.getByLabel('Rua')).toHaveCount(0)

  await page.getByLabel('Cidade da área de atendimento').fill('Recife')
  await page.getByLabel('UF da área de atendimento').fill('PE')
  await page.getByLabel('Bairro-base').fill('Boa Viagem')
  await page.getByLabel('Raio de atendimento (km)').fill('12')
  await page.getByRole('button', { name: 'Salvar' }).click()
  await expect(page.getByText('Alterações salvas.')).toBeVisible()
  expect(payloads).toHaveLength(1)
  expect(payloads[0]).toMatchObject({ cidade: 'Recife', estado: 'PE', bairro_atendimento: 'Boa Viagem', raio_km: 12, atende_domicilio: true, atende_local_proprio: false })
  for (const campoPrivado of ['cep', 'rua', 'numero', 'bairro']) expect(payloads[0]).not.toHaveProperty(campoPrivado)

  await page.goto('/profissionais/prestador-e2e')
  await expect(page.getByRole('heading', { name: 'Profissional' })).toBeVisible()
  await expect(page.locator('main')).toContainText('Boa Viagem, Recife, PE')
  await expect(page.locator('main')).toContainText('Em domicílio (até 12 km)')
  await expect(page.locator('main')).not.toContainText('Rua residencial privada')
  await expect(page.locator('main')).not.toContainText('Bairro residencial')
})
