import { ApiRequest, ok, route } from '@/server/http'
import { requireUser } from '@/server/auth/session'
import { AsaasService } from '@/server/services/asaas'
import { continuarAposTrial } from '@/server/services/assinaturas'

export const POST = route(async req => {
  const request = await ApiRequest.from(req)
  const user = await requireUser(request, ['veterinario', 'clinica', 'prestador'])
  const { subscriptionId, valorConfirmadoCentavos, aceite } = request.only(['subscriptionId', 'valorConfirmadoCentavos', 'aceite'])
  return ok(await continuarAposTrial(user, { subscriptionId, valorConfirmadoCentavos, aceite }, () => new AsaasService()))
})
