import { describe, it, expect } from 'vitest'
import { deslocamentoDoLocal, localDoPedido } from '@/server/services/pedidos-prestador'

describe('deslocamento do prestador', () => {
  it('só domicilio usa o buffer configurado', () => {
    expect(deslocamentoDoLocal('domicilio', 40)).toBe(40)
    expect(deslocamentoDoLocal('domicilio', 0)).toBe(0)
    expect(deslocamentoDoLocal('local_proprio', 40)).toBe(0)
    expect(deslocamentoDoLocal('domicilio', null)).toBe(0)
  })

  it('infere o local pelo nome gravado no pedido', () => {
    expect(localDoPedido('Domicílio do tutor')).toBe('domicilio')
    expect(localDoPedido('Local do profissional')).toBe('local_proprio')
    expect(localDoPedido(null)).toBe('local_proprio')
  })
})
