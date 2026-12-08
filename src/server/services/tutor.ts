import 'server-only'
import { Prisma } from '@/generated/prisma/client'
import { prisma } from '../db'
import { HttpError } from '../http'
import { creating } from '../lucid'
import { hashPassword } from '../auth/password'

type TutorRegistrationData = {
  nome: string
  email: string
  password: string
  celular: string
  endereco: { cep: string; rua: string; numero: string; bairro?: string; cidade: string; estado: string }
}

export async function registerTutor(data: TutorRegistrationData) {
  const { nome, email, password, celular, endereco } = data
  try {
    const hashed = await hashPassword(password)
    return await prisma.$transaction(async (tx) => {
      const user = await tx.user.create({
        data: creating({
          email: email.trim().toLowerCase(),
          password: hashed,
          userType: 'tutor',
          nome,
          celular: celular.replace(/\D/g, ''),
          cep: endereco.cep.replace(/\D/g, ''),
          cidade: endereco.cidade,
          estado: endereco.estado.toUpperCase(),
          ativo: 1,
        }),
      })
      return tx.tutor.create({ data: creating({ userId: user.id, cpf: null, endereco: {
        cep: endereco.cep.replace(/\D/g, ''), rua: endereco.rua, numero: endereco.numero,
        bairro: endereco.bairro || '', cidade: endereco.cidade, estado: endereco.estado.toUpperCase(),
      } }) })
    })
  } catch (error) {
    console.log(error)
    if (error instanceof Prisma.PrismaClientKnownRequestError && error.code === 'P2002') {
      const target = `${JSON.stringify(error.meta?.target ?? '')} ${error.message}`
      if (target.includes('email')) {
        throw new HttpError(422, { status: 422, message: 'Email já está em uso' })
      }
      throw new HttpError(422, { status: 422, message: 'Dados duplicados encontrados' })
    }
    throw new Error('Erro ao registrar tutor')
  }
}
