import { ApiRequest, badRequest, ok, route } from '@/server/http'
import { disponibilidade } from '@/server/services/pedidos-prestador'

/** GET /prestadores/:id/disponibilidade?servico_id=&data=YYYY-MM-DD&local=domicilio|local_proprio */
export const GET = route<{ id: string }>(async (req, { id }) => {
  const request = await ApiRequest.from(req)
  const servico_id = request.text('servico_id')
  const data = request.text('data')
  const localRaw = request.text('local')
  const local = localRaw === 'local_proprio' ? 'local_proprio' : 'domicilio'
  if (!servico_id || !data) return badRequest({ message: 'Informe servico_id e data' })
  if (localRaw && localRaw !== 'domicilio' && localRaw !== 'local_proprio') {
    return badRequest({ message: 'local deve ser domicilio ou local_proprio' })
  }
  return ok({ data: await disponibilidade(id, servico_id, data, local) })
})
