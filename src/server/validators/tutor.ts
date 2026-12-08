import 'server-only'
import vine from '@vinejs/vine'

export const createTutorValidator = vine.compile(
  vine.object({
    email: vine.string().trim().email(),
    password: vine.string().minLength(6).maxLength(255),
    nome: vine.string().trim().minLength(2).maxLength(100),
    celular: vine.string().trim().regex(/^\+?[\d\s()-]{10,20}$/),
    endereco: vine.object({
      cep: vine.string().trim().regex(/^\d{5}-?\d{3}$/),
      rua: vine.string().trim().minLength(2).maxLength(255),
      numero: vine.string().trim().minLength(1).maxLength(30),
      bairro: vine.string().trim().maxLength(255).optional(),
      cidade: vine.string().trim().minLength(2).maxLength(255),
      estado: vine.string().trim().regex(/^[a-zA-Z]{2}$/),
    }),
    genero: vine.enum(['masculino', 'feminino', 'outro']).optional(),
  })
)
