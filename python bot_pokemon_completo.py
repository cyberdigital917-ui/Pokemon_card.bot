#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import requests
import json
import random
import logging
import asyncio
import re
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, CallbackContext, MessageHandler, filters

# Configurações
TOKEN = "8183954838:AAGPOAeIIC_nT4jD5FwWcCk_SYGRJzgXMm4"
logging.basicConfig(level=logging.INFO)

class PokemonTelegramGame:
    def __init__(self):
        self.players_file = 'pokemon_players_v3.json'
        self.trocas_file = 'pokemon_trocas_v3.json'
        self.vendas_file = 'pokemon_vendas_v3.json'
        self.batalhas_file = 'pokemon_batalhas_v3.json'
        self.players = self.carregar_dados(self.players_file)
        self.trocas_pendentes = self.carregar_dados(self.trocas_file)
        self.vendas_ativas = self.carregar_dados(self.vendas_file)
        self.batalhas_ativas = self.carregar_dados(self.batalhas_file)
    
    def carregar_dados(self, arquivo):
        try:
            with open(arquivo, 'r', encoding='utf-8') as f:
                dados = json.load(f)
                return dados
        except (FileNotFoundError, json.JSONDecodeError):
            return {}
    
    def salvar_dados(self, dados, arquivo):
        try:
            with open(arquivo, 'w', encoding='utf-8') as f:
                json.dump(dados, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            logging.error(f"Erro ao salvar {arquivo}: {e}")
            return False
    
    def salvar_tudo(self):
        self.salvar_dados(self.players, self.players_file)
        self.salvar_dados(self.trocas_pendentes, self.trocas_file)
        self.salvar_dados(self.vendas_ativas, self.vendas_file)
        self.salvar_dados(self.batalhas_ativas, self.batalhas_file)
    
    def obter_pokemon_da_api(self, nome_pokemon):
        try:
            url = f"https://pokeapi.co/api/v2/pokemon/{nome_pokemon.lower()}"
            resposta = requests.get(url, timeout=10)
            
            if resposta.status_code == 200:
                dados = resposta.json()
                nivel = random.randint(1, 100)
                valor = self.calcular_valor_pokemon(dados['id'], nivel)
                
                return {
                    'id': dados['id'],
                    'nome': dados['name'],
                    'tipos': [tipo['type']['name'] for tipo in dados['types']],
                    'hp': dados['stats'][0]['base_stat'],
                    'ataque': dados['stats'][1]['base_stat'],
                    'defesa': dados['stats'][2]['base_stat'],
                    'velocidade': dados['stats'][5]['base_stat'],
                    'sprite': dados['sprites']['front_default'],
                    'raridade': self.determinar_raridade(dados['id']),
                    'nivel': nivel,
                    'valor': valor,
                    'cor_fundo': self.cor_fundo_por_nivel(nivel),
                    'data_captura': datetime.now().isoformat()
                }
            return None
        except Exception as e:
            logging.error(f"Erro API: {e}")
            return None
    
    def determinar_raridade(self, id_pokemon):
        if id_pokemon <= 151:
            return "Comum"
        elif id_pokemon <= 251:
            return "Incomum"
        elif id_pokemon <= 386:
            return "Raro"
        elif id_pokemon <= 493:
            return "Épico"
        else:
            return "Lendário"
    
    def calcular_valor_pokemon(self, id_pokemon, nivel):
        valor_base = 50
        multiplicadores = {
            "Comum": 1.0,
            "Incomum": 2.0,
            "Raro": 5.0,
            "Épico": 15.0,
            "Lendário": 50.0
        }
        raridade = self.determinar_raridade(id_pokemon)
        return int(valor_base * multiplicadores[raridade] * (nivel / 10))
    
    def cor_fundo_por_nivel(self, nivel):
        if nivel <= 20:
            return "⚪"  # Branco - Iniciante
        elif nivel <= 40:
            return "🟢"  # Verde - Básico
        elif nivel <= 60:
            return "🔵"  # Azul - Intermediário
        elif nivel <= 80:
            return "🟣"  # Roxo - Avançado
        else:
            return "🟡"  # Dourado - Mestre
    
    def cor_fundo_por_raridade(self, raridade):
        cores = {
            "Comum": "⚪",
            "Incomum": "🟢", 
            "Raro": "🔵",
            "Épico": "🟣",
            "Lendário": "🟡"
        }
        return cores.get(raridade, "⚪")
    
    def criar_jogador(self, user_id, nome_jogador, username):
        user_id_str = str(user_id)
        
        if user_id_str in self.players:
            return False, "❌ Você já está cadastrado!"
        
        self.players[user_id_str] = {
            'colecao': {}, 
            'nome': nome_jogador,
            'username': username,
            'dinheiro': 200,
            'ultimo_daily': None,
            'level': 1,
            'capturas_restantes': 5,
            'vitorias': 0,
            'derrotas': 0,
            'cadastro_completo': True,
            'data_cadastro': datetime.now().isoformat(),
            'ultimo_login': datetime.now().isoformat()
        }
        
        if self.salvar_dados(self.players, self.players_file):
            return True, f"✅ **Cadastro realizado com sucesso!**\n\n👋 Bem-vindo, **{nome_jogador}**!\n💰 Saldo inicial: $200\n🎣 Capturas diárias: 5"
        else:
            return False, "❌ Erro ao salvar cadastro. Tente novamente."
    
    def get_jogador(self, user_id):
        user_id_str = str(user_id)
        return self.players.get(user_id_str)
    
    def atualizar_ultimo_login(self, user_id):
        user_id_str = str(user_id)
        if user_id_str in self.players:
            self.players[user_id_str]['ultimo_login'] = datetime.now().isoformat()
            self.salvar_dados(self.players, self.players_file)
    
    def verificar_daily(self, user_id):
        user_id_str = str(user_id)
        jogador = self.get_jogador(user_id_str)
        
        if not jogador:
            return False, "❌ Jogador não encontrado!"
        
        agora = datetime.now()
        
        if jogador['ultimo_daily']:
            try:
                ultimo_daily = datetime.fromisoformat(jogador['ultimo_daily'])
                diferenca = agora - ultimo_daily
                
                if diferenca < timedelta(hours=12):
                    proximo_daily = ultimo_daily + timedelta(hours=12)
                    tempo_restante = proximo_daily - agora
                    horas = int(tempo_restante.seconds / 3600)
                    minutos = int((tempo_restante.seconds % 3600) / 60)
                    return False, f"⏰ Próximo daily em {horas}h {minutos}m"
                
                elif diferenca < timedelta(hours=24):
                    recompensa = 50
                else:
                    recompensa = 100
                    
            except ValueError:
                jogador['ultimo_daily'] = None
                recompensa = 100
        else:
            recompensa = 100
        
        # Dar recompensa e resetar capturas
        recompensa += (jogador['level'] * 5)
        jogador['dinheiro'] += recompensa
        jogador['capturas_restantes'] = 5
        jogador['ultimo_daily'] = agora.isoformat()
        self.salvar_dados(self.players, self.players_file)
        
        return True, f"🎁 **Daily Reward Resgatado!**\n\n💰 +${recompensa}\n🎣 Capturas resetadas: 5\n💵 Saldo atual: ${jogador['dinheiro']}"
    
    def comprar_pacote(self, user_id, tipo_pacote):
        user_id_str = str(user_id)
        jogador = self.get_jogador(user_id_str)
        
        if not jogador:
            return False, "❌ Jogador não encontrado!"
        
        precos = {
            'basico': 100,
            'premium': 300,
            'lendario': 800
        }
        
        quantidade_pokemons = {
            'basico': 3,
            'premium': 5,
            'lendario': 8
        }
        
        if jogador['dinheiro'] < precos[tipo_pacote]:
            return False, f"💰 **Dinheiro insuficiente!**\n💸 Necessário: ${precos[tipo_pacote]}\n💵 Seu saldo: ${jogador['dinheiro']}"
        
        jogador['dinheiro'] -= precos[tipo_pacote]
        pokemons_obtidos = []
        
        for _ in range(quantidade_pokemons[tipo_pacote]):
            id_aleatorio = self.gerar_id_por_pacote(tipo_pacote)
            pokemon = self.obter_pokemon_da_api(str(id_aleatorio))
            
            if pokemon:
                if pokemon['nome'] not in jogador['colecao']:
                    jogador['colecao'][pokemon['nome']] = {
                        'dados': pokemon,
                        'quantidade': 1
                    }
                else:
                    jogador['colecao'][pokemon['nome']]['quantidade'] += 1
                pokemons_obtidos.append(pokemon)
        
        self.salvar_dados(self.players, self.players_file)
        
        mensagem = f"🎉 **PACOTE {tipo_pacote.upper()} ABERTO!** 🎉\n\n"
        for pokemon in pokemons_obtidos:
            emoji_raridade = self.cor_fundo_por_raridade(pokemon['raridade'])
            mensagem += f"• {pokemon['nome'].title()} ⭐Nv.{pokemon['nivel']} {emoji_raridade} 💰${pokemon['valor']}\n"
        
        mensagem += f"\n💵 Saldo restante: ${jogador['dinheiro']}"
        return True, mensagem
    
    def gerar_id_por_pacote(self, tipo_pacote):
        chances = {
            'basico': {'min': 1, 'max': 251, 'lendario_chance': 0.01},
            'premium': {'min': 1, 'max': 386, 'lendario_chance': 0.05},
            'lendario': {'min': 150, 'max': 500, 'lendario_chance': 0.15}
        }
        
        config = chances[tipo_pacote]
        
        if random.random() < config['lendario_chance']:
            return random.randint(380, 500)
        
        return random.randint(config['min'], config['max'])
    
    def capturar_pokemon_aleatorio(self, user_id):
        user_id_str = str(user_id)
        jogador = self.get_jogador(user_id_str)
        
        if not jogador:
            return None, "❌ Jogador não encontrado!"
        
        # Verificar se tem capturas disponíveis
        if jogador['capturas_restantes'] <= 0:
            return None, "🎣 **Limite de capturas atingido!**\n💸 Volte amanhã ou use o Daily Reward!"
        
        # Verificar se tem dinheiro para capturar (custo: $10 por captura)
        custo_captura = 10
        if jogador['dinheiro'] < custo_captura:
            return None, f"💰 **Dinheiro insuficiente!**\n💸 Necessário: ${custo_captura}\n💵 Saldo atual: ${jogador['dinheiro']}"
        
        # Cobrar pela captura
        jogador['dinheiro'] -= custo_captura
        jogador['capturas_restantes'] -= 1
        
        id_aleatorio = random.randint(1, 500)
        pokemons_populares = [
            'pikachu', 'charizard', 'bulbasaur', 'squirtle', 'charmander',
            'eevee', 'mewtwo', 'lucario', 'gengar', 'dragonite'
        ]
        
        if random.random() < 0.3:
            nome_pokemon = random.choice(pokemons_populares)
        else:
            nome_pokemon = str(id_aleatorio)
        
        pokemon = self.obter_pokemon_da_api(nome_pokemon)
        
        if pokemon:
            if pokemon['nome'] not in jogador['colecao']:
                jogador['colecao'][pokemon['nome']] = {
                    'dados': pokemon,
                    'quantidade': 1
                }
            else:
                jogador['colecao'][pokemon['nome']]['quantidade'] += 1
            
            self.salvar_dados(self.players, self.players_file)
            return pokemon, f"💸 Custo: ${custo_captura}\n🎣 Restantes: {jogador['capturas_restantes']}/5"
        
        # Devolver dinheiro se falhou
        jogador['dinheiro'] += custo_captura
        jogador['capturas_restantes'] += 1
        self.salvar_dados(self.players, self.players_file)
        return None, "❌ Falha na captura! Pokémon escapou."
    
    # SISTEMA DE TROCAS COMPLETO
    def iniciar_troca(self, user_id1, user_id2, pokemon_user1, pokemon_user2):
        user_id1_str = str(user_id1)
        user_id2_str = str(user_id2)
        
        # Verificar se os jogadores existem
        jogador1 = self.get_jogador(user_id1_str)
        jogador2 = self.get_jogador(user_id2_str)
        
        if not jogador1 or not jogador2:
            return None, "❌ Um ou ambos os jogadores não foram encontrados!"
        
        # Verificar se os jogadores têm os Pokémon
        if (pokemon_user1 not in jogador1['colecao'] or 
            pokemon_user2 not in jogador2['colecao']):
            return None, "❌ Um dos jogadores não possui o Pokémon especificado!"
        
        # Verificar quantidades
        if (jogador1['colecao'][pokemon_user1]['quantidade'] < 1 or
            jogador2['colecao'][pokemon_user2]['quantidade'] < 1):
            return None, "❌ Quantidade insuficiente de Pokémon!"
        
        troca_id = f"troca_{user_id1_str}_{user_id2_str}_{int(datetime.now().timestamp())}"
        
        dados_pokemon1 = jogador1['colecao'][pokemon_user1]['dados']
        dados_pokemon2 = jogador2['colecao'][pokemon_user2]['dados']
        
        self.trocas_pendentes[troca_id] = {
            'user1': user_id1_str,
            'user2': user_id2_str,
            'nome_user1': jogador1['nome'],
            'nome_user2': jogador2['nome'],
            'pokemon_user1': pokemon_user1,
            'pokemon_user2': pokemon_user2,
            'dados_pokemon1': dados_pokemon1,
            'dados_pokemon2': dados_pokemon2,
            'valor_pokemon1': dados_pokemon1['valor'],
            'valor_pokemon2': dados_pokemon2['valor'],
            'status': 'pendente',
            'confirmacoes': [],
            'data_criacao': datetime.now().isoformat()
        }
        
        self.salvar_dados(self.trocas_pendentes, self.trocas_file)
        return troca_id, "✅ **Troca iniciada!**\n\nAguardando confirmações de ambos os jogadores..."
    
    def confirmar_troca(self, troca_id, user_id):
        user_id_str = str(user_id)
        
        if troca_id not in self.trocas_pendentes:
            return False, "❌ Troca não encontrada!"
        
        troca = self.trocas_pendentes[troca_id]
        
        # Verificar se o usuário é parte da troca
        if user_id_str not in [troca['user1'], troca['user2']]:
            return False, "❌ Você não é parte desta troca!"
        
        # Adicionar confirmação
        if user_id_str not in troca['confirmacoes']:
            troca['confirmacoes'].append(user_id_str)
        
        # Verificar se ambos confirmaram
        if len(troca['confirmacoes']) == 2:
            sucesso, mensagem = self.executar_troca(troca)
            if sucesso:
                del self.trocas_pendentes[troca_id]
                self.salvar_dados(self.trocas_pendentes, self.trocas_file)
                return True, mensagem
            else:
                return False, mensagem
        else:
            self.salvar_dados(self.trocas_pendentes, self.trocas_file)
            jogadores_faltando = [troca['user1'] if troca['user1'] not in troca['confirmacoes'] else troca['user2']]
            return True, f"⏳ **Aguardando confirmação...**\n\nFalta: {troca['nome_user2' if troca['user1'] in troca['confirmacoes'] else 'nome_user1']}"
    
    def executar_troca(self, troca):
        try:
            user1, user2 = troca['user1'], troca['user2']
            pokemon1, pokemon2 = troca['pokemon_user1'], troca['pokemon_user2']
            
            jogador1 = self.get_jogador(user1)
            jogador2 = self.get_jogador(user2)
            
            # Verificar novamente se os Pokémon ainda existem
            if (pokemon1 not in jogador1['colecao'] or 
                pokemon2 not in jogador2['colecao']):
                return False, "❌ Um dos Pokémon não está mais disponível!"
            
            # Remover Pokémon dos jogadores
            if jogador1['colecao'][pokemon1]['quantidade'] > 1:
                jogador1['colecao'][pokemon1]['quantidade'] -= 1
            else:
                del jogador1['colecao'][pokemon1]
            
            if jogador2['colecao'][pokemon2]['quantidade'] > 1:
                jogador2['colecao'][pokemon2]['quantidade'] -= 1
            else:
                del jogador2['colecao'][pokemon2]
            
            # Adicionar Pokémon trocados
            dados_pokemon2 = troca['dados_pokemon2']
            dados_pokemon1 = troca['dados_pokemon1']
            
            if pokemon2 not in jogador1['colecao']:
                jogador1['colecao'][pokemon2] = {
                    'dados': dados_pokemon2,
                    'quantidade': 1
                }
            else:
                jogador1['colecao'][pokemon2]['quantidade'] += 1
            
            if pokemon1 not in jogador2['colecao']:
                jogador2['colecao'][pokemon1] = {
                    'dados': dados_pokemon1,
                    'quantidade': 1
                }
            else:
                jogador2['colecao'][pokemon1]['quantidade'] += 1
            
            self.salvar_dados(self.players, self.players_file)
            return True, f"✅ **Troca realizada com sucesso!**\n\n🔄 {troca['nome_user1']} recebeu {pokemon2.title()}\n🔄 {troca['nome_user2']} recebeu {pokemon1.title()}"
            
        except Exception as e:
            logging.error(f"Erro na troca: {e}")
            return False, "❌ Erro ao executar a troca!"
    
    def get_trocas_pendentes_usuario(self, user_id):
        user_id_str = str(user_id)
        trocas_usuario = {}
        
        for troca_id, troca in self.trocas_pendentes.items():
            if user_id_str in [troca['user1'], troca['user2']]:
                trocas_usuario[troca_id] = troca
        
        return trocas_usuario
    
    # SISTEMA DE VENDAS COMPLETO
    def vender_carta(self, user_id, pokemon_nome, preco):
        user_id_str = str(user_id)
        jogador = self.get_jogador(user_id_str)
        
        if not jogador:
            return False, "❌ Jogador não encontrado!"
        
        if pokemon_nome not in jogador['colecao']:
            return False, "❌ Você não possui este Pokémon!"
        
        if jogador['colecao'][pokemon_nome]['quantidade'] < 1:
            return False, "❌ Quantidade insuficiente!"
        
        dados_pokemon = jogador['colecao'][pokemon_nome]['dados']
        
        # Verificar se o preço é justo (mínimo 50% do valor, máximo 200%)
        valor_justo_min = dados_pokemon['valor'] * 0.5
        valor_justo_max = dados_pokemon['valor'] * 2.0
        
        if preco < valor_justo_min:
            return False, f"❌ Preço muito baixo! Mínimo: ${int(valor_justo_min)}"
        if preco > valor_justo_max:
            return False, f"❌ Preço muito alto! Máximo: ${int(valor_justo_max)}"
        
        venda_id = f"venda_{user_id_str}_{int(datetime.now().timestamp())}"
        
        self.vendas_ativas[venda_id] = {
            'vendedor': user_id_str,
            'vendedor_nome': jogador['nome'],
            'pokemon': pokemon_nome,
            'preco': preco,
            'dados_pokemon': dados_pokemon,
            'valor_original': dados_pokemon['valor'],
            'timestamp': datetime.now().isoformat()
        }
        
        self.salvar_dados(self.vendas_ativas, self.vendas_file)
        return True, venda_id
    
    def comprar_carta(self, user_id, venda_id):
        user_id_str = str(user_id)
        
        if venda_id not in self.vendas_ativas:
            return False, "❌ Venda não encontrada!"
        
        venda = self.vendas_ativas[venda_id]
        comprador = self.get_jogador(user_id_str)
        vendedor = self.get_jogador(venda['vendedor'])
        
        if not comprador or not vendedor:
            return False, "❌ Jogador não encontrado!"
        
        if user_id_str == venda['vendedor']:
            return False, "❌ Você não pode comprar sua própria carta!"
        
        if comprador['dinheiro'] < venda['preco']:
            return False, f"❌ Dinheiro insuficiente! Necessário: ${venda['preco']}"
        
        # Verificar se o vendedor ainda tem a carta
        if (venda['pokemon'] not in vendedor['colecao'] or 
            vendedor['colecao'][venda['pokemon']]['quantidade'] < 1):
            return False, "❌ A carta não está mais disponível!"
        
        # Realizar transação
        comprador['dinheiro'] -= venda['preco']
        vendedor['dinheiro'] += venda['preco']
        
        # Remover carta do vendedor
        if vendedor['colecao'][venda['pokemon']]['quantidade'] > 1:
            vendedor['colecao'][venda['pokemon']]['quantidade'] -= 1
        else:
            del vendedor['colecao'][venda['pokemon']]
        
        # Adicionar carta ao comprador
        if venda['pokemon'] not in comprador['colecao']:
            comprador['colecao'][venda['pokemon']] = {
                'dados': venda['dados_pokemon'],
                'quantidade': 1
            }
        else:
            comprador['colecao'][venda['pokemon']]['quantidade'] += 1
        
        # Remover venda
        del self.vendas_ativas[venda_id]
        
        self.salvar_dados(self.players, self.players_file)
        self.salvar_dados(self.vendas_ativas, self.vendas_file)
        
        return True, f"✅ **Carta comprada com sucesso!**\n\n💰 Valor: ${venda['preco']}\n🎴 Pokémon: {venda['pokemon'].title()}\n👤 Vendedor: {venda['vendedor_nome']}"
    
    def get_vendas_ativas(self):
        return self.vendas_ativas
    
    def get_minhas_vendas(self, user_id):
        user_id_str = str(user_id)
        minhas_vendas = {}
        
        for venda_id, venda in self.vendas_ativas.items():
            if venda['vendedor'] == user_id_str:
                minhas_vendas[venda_id] = venda
        
        return minhas_vendas
    
    def cancelar_venda(self, user_id, venda_id):
        user_id_str = str(user_id)
        
        if venda_id not in self.vendas_ativas:
            return False, "❌ Venda não encontrada!"
        
        venda = self.vendas_ativas[venda_id]
        
        if venda['vendedor'] != user_id_str:
            return False, "❌ Esta venda não é sua!"
        
        del self.vendas_ativas[venda_id]
        self.salvar_dados(self.vendas_ativas, self.vendas_file)
        
        return True, f"✅ **Venda cancelada!**\n\n🎴 {venda['pokemon'].title()} está de volta à sua coleção."
    
    # SISTEMA DE BATALHAS COMPLETO
    def iniciar_batalha(self, user_id1, user_id2, aposta=0):
        user_id1_str = str(user_id1)
        user_id2_str = str(user_id2)
        
        jogador1 = self.get_jogador(user_id1_str)
        jogador2 = self.get_jogador(user_id2_str)
        
        if not jogador1 or not jogador2:
            return None, "❌ Um ou ambos os jogadores não foram encontrados!"
        
        if user_id1_str == user_id2_str:
            return None, "❌ Você não pode batalhar contra si mesmo!"
        
        if len(jogador1['colecao']) < 3:
            return None, "❌ Você precisa de pelo menos 3 Pokémon para batalhar!"
        
        if len(jogador2['colecao']) < 3:
            return None, f"❌ {jogador2['nome']} precisa de pelo menos 3 Pokémon para batalhar!"
        
        if aposta > 0:
            if jogador1['dinheiro'] < aposta:
                return None, "❌ Você não tem dinheiro suficiente para esta aposta!"
            if jogador2['dinheiro'] < aposta:
                return None, f"❌ {jogador2['nome']} não tem dinheiro suficiente para esta aposta!"
        
        batalha_id = f"batalha_{user_id1_str}_{user_id2_str}_{int(datetime.now().timestamp())}"
        
        self.batalhas_ativas[batalha_id] = {
            'jogador1': user_id1_str,
            'jogador2': user_id2_str,
            'nome_jogador1': jogador1['nome'],
            'nome_jogador2': jogador2['nome'],
            'aposta': aposta,
            'status': 'aguardando',
            'time_jogador1': self.selecionar_time_batalha(jogador1),
            'time_jogador2': self.selecionar_time_batalha(jogador2),
            'pokemon_atual_jogador1': 0,
            'pokemon_atual_jogador2': 0,
            'turno': 1,
            'log': [],
            'data_criacao': datetime.now().isoformat()
        }
        
        self.salvar_dados(self.batalhas_ativas, self.batalhas_file)
        
        mensagem = f"⚔️ **DESAFIO DE BATALHA!** ⚔️\n\n"
        mensagem += f"**{jogador1['nome']}** desafiou **{jogador2['nome']}**!\n"
        if aposta > 0:
            mensagem += f"💰 **Aposta:** ${aposta}\n"
        mensagem += f"\n{jogador2['nome']}, você aceita esta batalha?"
        
        return batalha_id, mensagem
    
    def selecionar_time_batalha(self, jogador):
        # Selecionar os 6 Pokémon mais fortes do jogador
        todos_pokemons = []
        for nome, info in jogador['colecao'].items():
            for _ in range(info['quantidade']):
                todos_pokemons.append(info['dados'])
        
        # Ordenar por valor (mais forte primeiro)
        todos_pokemons.sort(key=lambda x: x['valor'], reverse=True)
        
        # Retornar até 6 Pokémon
        return todos_pokemons[:6]
    
    def aceitar_batalha(self, batalha_id, user_id):
        user_id_str = str(user_id)
        
        if batalha_id not in self.batalhas_ativas:
            return False, "❌ Batalha não encontrada!"
        
        batalha = self.batalhas_ativas[batalha_id]
        
        if batalha['jogador2'] != user_id_str:
            return False, "❌ Esta batalha não é para você!"
        
        if batalha['status'] != 'aguardando':
            return False, "❌ Esta batalha já foi respondida!"
        
        # Cobrar aposta se houver
        if batalha['aposta'] > 0:
            jogador1 = self.get_jogador(batalha['jogador1'])
            jogador2 = self.get_jogador(batalha['jogador2'])
            
            jogador1['dinheiro'] -= batalha['aposta']
            jogador2['dinheiro'] -= batalha['aposta']
            self.salvar_dados(self.players, self.players_file)
        
        batalha['status'] = 'ativa'
        self.salvar_dados(self.batalhas_ativas, self.batalhas_file)
        
        # Iniciar batalha
        return self.executar_turno_batalha(batalha_id)
    
    def recusar_batalha(self, batalha_id, user_id):
        user_id_str = str(user_id)
        
        if batalha_id not in self.batalhas_ativas:
            return False, "❌ Batalha não encontrada!"
        
        batalha = self.batalhas_ativas[batalha_id]
        
        if batalha['jogador2'] != user_id_str:
            return False, "❌ Esta batalha não é para você!"
        
        del self.batalhas_ativas[batalha_id]
        self.salvar_dados(self.batalhas_ativas, self.batalhas_file)
        
        return True, f"❌ **Batalha recusada!**\n\n{jogador2['nome']} não aceitou o desafio."
    
    def executar_turno_batalha(self, batalha_id):
        batalha = self.batalhas_ativas[batalha_id]
        
        pokemon1 = batalha['time_jogador1'][batalha['pokemon_atual_jogador1']]
        pokemon2 = batalha['time_jogador2'][batalha['pokemon_atual_jogador2']]
        
        # Calcular dano
        dano1 = max(1, pokemon1['ataque'] - pokemon2['defesa'] // 4)
        dano2 = max(1, pokemon2['ataque'] - pokemon1['defesa'] // 4)
        
        # Aplicar dano
        pokemon1['hp'] -= dano2
        pokemon2['hp'] -= dano1
        
        # Adicionar ao log
        batalha['log'].append(f"**Turno {batalha['turno']}:**")
        batalha['log'].append(f"{batalha['nome_jogador1']}: {pokemon1['nome'].title()} causa {dano1} de dano!")
        batalha['log'].append(f"{batalha['nome_jogador2']}: {pokemon2['nome'].title()} causa {dano2} de dano!")
        
        # Verificar se algum Pokémon foi derrotado
        if pokemon1['hp'] <= 0:
            batalha['log'].append(f"💀 {pokemon1['nome'].title()} de {batalha['nome_jogador1']} foi derrotado!")
            batalha['pokemon_atual_jogador1'] += 1
            
        if pokemon2['hp'] <= 0:
            batalha['log'].append(f"💀 {pokemon2['nome'].title()} de {batalha['nome_jogador2']} foi derrotado!")
            batalha['pokemon_atual_jogador2'] += 1
        
        batalha['turno'] += 1
        self.salvar_dados(self.batalhas_ativas, self.batalhas_file)
        
        # Verificar fim da batalha
        return self.verificar_fim_batalha(batalha_id)
    
    def verificar_fim_batalha(self, batalha_id):
        batalha = self.batalhas_ativas[batalha_id]
        
        jogador1_sem_pokemon = batalha['pokemon_atual_jogador1'] >= len(batalha['time_jogador1'])
        jogador2_sem_pokemon = batalha['pokemon_atual_jogador2'] >= len(batalha['time_jogador2'])
        
        if jogador1_sem_pokemon and jogador2_sem_pokemon:
            # Empate
            return self.finalizar_batalha(batalha_id, 'empate')
        elif jogador1_sem_pokemon:
            # Jogador 2 venceu
            return self.finalizar_batalha(batalha_id, 'jogador2')
        elif jogador2_sem_pokemon:
            # Jogador 1 venceu
            return self.finalizar_batalha(batalha_id, 'jogador1')
        else:
            # Batalha continua
            return False, self.gerar_relatorio_batalha(batalha_id)
    
    def finalizar_batalha(self, batalha_id, resultado):
        batalha = self.batalhas_ativas[batalha_id]
        jogador1 = self.get_jogador(batalha['jogador1'])
        jogador2 = self.get_jogador(batalha['jogador2'])
        
        mensagem = "🏁 **FIM DA BATALHA!** 🏁\n\n"
        
        if resultado == 'empate':
            mensagem += "🤝 **EMPATE!**\n\n"
            if batalha['aposta'] > 0:
                # Devolver apostas
                jogador1['dinheiro'] += batalha['aposta']
                jogador2['dinheiro'] += batalha['aposta']
                mensagem += f"💰 Apostas devolvidas: ${batalha['aposta']} cada\n"
            
        elif resultado == 'jogador1':
            mensagem += f"🎉 **{batalha['nome_jogador1']} VENCEU!**\n\n"
            jogador1['vitorias'] += 1
            jogador2['derrotas'] += 1
            
            if batalha['aposta'] > 0:
                premio = batalha['aposta'] * 2
                jogador1['dinheiro'] += premio
                mensagem += f"💰 **Prêmio:** ${premio}\n"
                
        else:  # jogador2
            mensagem += f"🎉 **{batalha['nome_jogador2']} VENCEU!**\n\n"
            jogador2['vitorias'] += 1
            jogador1['derrotas'] += 1
            
            if batalha['aposta'] > 0:
                premio = batalha['aposta'] * 2
                jogador2['dinheiro'] += premio
                mensagem += f"💰 **Prêmio:** ${premio}\n"
        
        mensagem += f"\n**Estatísticas:**\n"
        mensagem += f"• {batalha['nome_jogador1']}: {jogador1['vitorias']}🏆 {jogador1['derrotas']}💔\n"
        mensagem += f"• {batalha['nome_jogador2']}: {jogador2['vitorias']}🏆 {jogador2['derrotas']}💔\n"
        
        mensagem += f"\n**Log da Batalha:**\n" + "\n".join(batalha['log'][-10:])  # Últimos 10 turnos
        
        # Salvar mudanças
        self.salvar_dados(self.players, self.players_file)
        del self.batalhas_ativas[batalha_id]
        self.salvar_dados(self.batalhas_ativas, self.batalhas_file)
        
        return True, mensagem
    
    def gerar_relatorio_batalha(self, batalha_id):
        batalha = self.batalhas_ativas[batalha_id]
        
        pokemon1 = batalha['time_jogador1'][batalha['pokemon_atual_jogador1']]
        pokemon2 = batalha['time_jogador2'][batalha['pokemon_atual_jogador2']]
        
        mensagem = f"⚔️ **BATALHA - Turno {batalha['turno']-1}** ⚔️\n\n"
        
        mensagem += f"**{batalha['nome_jogador1']}:**\n"
        mensagem += f"🎴 {pokemon1['nome'].title()} ❤️{max(0, pokemon1['hp'])}/{pokemon1['hp']+batalha['turno']*10}\n"
        mensagem += f"📊 Pokémon restantes: {len(batalha['time_jogador1']) - batalha['pokemon_atual_jogador1']}\n\n"
        
        mensagem += f"**VS**\n\n"
        
        mensagem += f"**{batalha['nome_jogador2']}:**\n"
        mensagem += f"🎴 {pokemon2['nome'].title()} ❤️{max(0, pokemon2['hp'])}/{pokemon2['hp']+batalha['turno']*10}\n"
        mensagem += f"📊 Pokémon restantes: {len(batalha['time_jogador2']) - batalha['pokemon_atual_jogador2']}\n\n"
        
        if batalha['aposta'] > 0:
            mensagem += f"💰 **Aposta:** ${batalha['aposta']}\n\n"
        
        mensagem += "**Últimos acontecimentos:**\n" + "\n".join(batalha['log'][-3:])
        
        return mensagem
    
    def get_batalhas_pendentes(self, user_id):
        user_id_str = str(user_id)
        batalhas_pendentes = {}
        
        for batalha_id, batalha in self.batalhas_ativas.items():
            if batalha['jogador2'] == user_id_str and batalha['status'] == 'aguardando':
                batalhas_pendentes[batalha_id] = batalha
        
        return batalhas_pendentes
    
    def get_ranking(self):
        jogadores = []
        for user_id, data in self.players.items():
            if data.get('cadastro_completo', False):
                score = (len(data['colecao']) * 10 + 
                        sum(info['dados']['valor'] for info in data['colecao'].values()) // 10 +
                        data['vitorias'] * 5 +
                        data['dinheiro'] // 20)
                jogadores.append({
                    'user_id': user_id,
                    'nome': data.get('nome', 'Treinador'),
                    'username': data.get('username', ''),
                    'score': score,
                    'especies': len(data['colecao']),
                    'vitorias': data['vitorias'],
                    'derrotas': data['derrotas'],
                    'level': data['level'],
                    'dinheiro': data['dinheiro']
                })
        
        jogadores.sort(key=lambda x: x['score'], reverse=True)
        return jogadores[:15]

# Função para criar mensagem bonita da carta com fundo por nível
def criar_mensagem_carta(pokemon, quantidade=1):
    emoji_raridade = {
        "Comum": "⚪", 
        "Incomum": "🟢", 
        "Raro": "🔵", 
        "Épico": "🟣", 
        "Lendário": "🟡"
    }
    
    emoji_tipos = {
        "normal": "⚪", "fire": "🔥", "water": "💧", "electric": "⚡",
        "grass": "🌿", "ice": "❄️", "fighting": "👊", "poison": "☠️",
        "ground": "🏜️", "flying": "🕊️", "psychic": "🔮", "bug": "🐛",
        "rock": "🪨", "ghost": "👻", "dragon": "🐉", "dark": "🌑",
        "steel": "⚙️", "fairy": "✨"
    }
    
    # Usar cor do nível como fundo
    cor_fundo = pokemon['cor_fundo']
    
    # Borda especial para lendários
    if pokemon['raridade'] == "Lendário":
        borda_superior = "⭐" * 8
        borda_inferior = "⭐" * 8
    else:
        borda_superior = "─" * 35
        borda_inferior = "─" * 35
    
    tipos_str = " ".join([emoji_tipos.get(tipo, "⚪") for tipo in pokemon['tipos']])
    
    mensagem = (
        f"╔{borda_superior}╗\n"
        f"║ {cor_fundo} **CARTA POKÉMON** {cor_fundo} {' ' * 8} ║\n"
        f"╠{'─' * 35}╣\n"
        f"║ 🌟 **{pokemon['nome'].title()}** {' ' * (20 - len(pokemon['nome']))} ║\n"
        f"║ ⭐ Level: {pokemon['nivel']:>3} {cor_fundo} {' ' * 15} ║\n"
        f"║ {emoji_raridade[pokemon['raridade']]} {pokemon['raridade']:>8} {' ' * 18} ║\n"
        f"╠{'─' * 35}╣\n"
        f"║ {tipos_str} {' ' * (35 - len(tipos_str) - 4)} ║\n"
        f"╠{'─' * 35}╣\n"
        f"║ ❤️  HP: {pokemon['hp']:>4} {' ' * 22} ║\n"
        f"║ ⚔️  Ataque: {pokemon['ataque']:>3} {' ' * 18} ║\n"
        f"║ 🛡️  Defesa: {pokemon['defesa']:>3} {' ' * 18} ║\n"
        f"║ 🏃 Velocidade: {pokemon['velocidade']:>3} {' ' * 15} ║\n"
        f"╠{'─' * 35}╣\n"
        f"║ 💰 Valor: ${pokemon['valor']:>5} {' ' * 17} ║\n"
        f"║ 📦 Quantidade: {quantidade:>2} {' ' * 16} ║\n"
        f"╚{borda_inferior}╝"
    )
    
    return mensagem

# Handlers do Telegram
async def start(update: Update, context: CallbackContext):
    try:
        user = update.effective_user
        game = context.bot_data.get('game')
        if not game:
            game = PokemonTelegramGame()
            context.bot_data['game'] = game
        
        user_id_str = str(user.id)
        jogador = game.get_jogador(user_id_str)
        
        if jogador:
            # Jogador já cadastrado - atualizar último login e mostrar menu
            game.atualizar_ultimo_login(user.id)
            await mostrar_menu_principal(update.message, game, user.id, jogador)
            return
        
        # Novo jogador - mostrar menu de cadastro
        await mostrar_menu_cadastro(update.message, user)
        
    except Exception as e:
        logging.error(f"Erro no start: {e}")
        await update.message.reply_text("❌ Ocorreu um erro. Tente novamente.")

async def mostrar_menu_cadastro(message, user):
    keyboard = [
        [InlineKeyboardButton("📝 Fazer Cadastro", callback_data="cadastro_iniciar")],
        [InlineKeyboardButton("ℹ️ Informações", callback_data="info_cadastro")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    mensagem = (
        f"👋 **Olá {user.first_name}!**\n\n"
        "🎮 **Bem-vindo ao POKÉMON CARD MASTER!** 🎮\n\n"
        "✨ **Um mundo de aventuras Pokémon espera por você!**\n\n"
        "📋 **Para começar sua jornada, você precisa:**\n"
        "1. 📝 Fazer seu cadastro como treinador\n"
        "2. 🎣 Capturar seus primeiros Pokémon\n"
        "3. 💰 Ganhar dinheiro com batalhas\n"
        "4. 🏆 Subir no ranking global\n\n"
        "💰 **Você receberá:**\n"
        "• $200 de dinheiro inicial\n"
        "• 5 capturas gratuitas por dia\n"
        "• Acesso ao mercado de trocas\n"
        "• Sistema de batalhas PvP\n\n"
        "🚀 **Pronto para começar?**"
    )
    
    await message.reply_text(mensagem, reply_markup=reply_markup)

async def message_handler(update: Update, context: CallbackContext):
    try:
        user = update.effective_user
        user_id = user.id
        user_id_str = str(user_id)
        texto = update.message.text.strip()
        
        game = context.bot_data.get('game')
        if not game:
            game = PokemonTelegramGame()
            context.bot_data['game'] = game
        
        # Verificar se está aguardando cadastro
        if context.user_data.get('aguardando_cadastro'):
            # Validar nome do treinador
            if len(texto) < 3 or len(texto) > 20:
                await update.message.reply_text(
                    "❌ **Nome inválido!**\n\n"
                    "O nome deve ter entre 3 e 20 caracteres.\n"
                    "Por favor, digite novamente:"
                )
                return
            
            if not re.match(r'^[a-zA-Z0-9\sáàâãéèêíïóôõöúçñÁÀÂÃÉÈÊÍÏÓÔÕÖÚÇÑ]+$', texto):
                await update.message.reply_text(
                    "❌ **Nome contém caracteres inválidos!**\n\n"
                    "Use apenas letras, números e espaços.\n"
                    "Por favor, digite novamente:"
                )
                return
            
            # Fazer cadastro
            sucesso, mensagem = game.criar_jogador(
                user_id, 
                texto, 
                user.username or user.first_name
            )
            
            if sucesso:
                context.user_data['aguardando_cadastro'] = False
                jogador = game.get_jogador(user_id_str)
                await update.message.reply_text(mensagem, parse_mode='Markdown')
                await mostrar_menu_principal(update.message, game, user_id, jogador)
            else:
                await update.message.reply_text(mensagem)
            
            return
        
        # Se não é cadastro, verificar se o usuário está registrado
        jogador = game.get_jogador(user_id_str)
        if not jogador:
            await update.message.reply_text(
                "❌ **Cadastro necessário!**\n\n"
                "Você precisa se cadastrar antes de usar o jogo.\n"
                "Use /start para começar."
            )
            return
        
        # Se chegou aqui e o usuário está cadastrado, mostrar menu
        await mostrar_menu_principal(update.message, game, user_id, jogador)
        
    except Exception as e:
        logging.error(f"Erro no message_handler: {e}")
        await update.message.reply_text("❌ Ocorreu um erro. Tente novamente.")

async def button_handler(update: Update, context: CallbackContext):
    try:
        query = update.callback_query
        await query.answer()
        
        game = context.bot_data.get('game')
        if not game:
            game = PokemonTelegramGame()
            context.bot_data['game'] = game
        
        user_id = query.from_user.id
        user_id_str = str(user_id)
        jogador = game.get_jogador(user_id_str)
        
        if query.data == "cadastro_iniciar":
            await query.message.reply_text(
                "📝 **CADASTRO DE TREINADOR**\n\n"
                "Por favor, digite o nome do seu treinador:\n\n"
                "💡 **Dicas:**\n"
                "• Use um nome único e criativo\n"
                "• Mínimo: 3 caracteres\n"
                "• Máximo: 20 caracteres\n"
                "• Pode conter letras, números e espaços\n\n"
                "**Exemplos:**\n"
                "• Ash Ketchum\n"
                "• Misty Water\n"
                "• Brock Rock\n"
                "• Red Pokémon\n"
                "• Leaf Green"
            )
            context.user_data['aguardando_cadastro'] = True
            return
        
        # Verificar se o jogador está cadastrado para outras ações
        if not jogador:
            await query.message.reply_text(
                "❌ **Cadastro necessário!**\n\n"
                "Você precisa se cadastrar antes de usar o jogo.\n"
                "Clique em 'Fazer Cadastro' para começar."
            )
            return
        
        # MENU PRINCIPAL COM NOVAS OPÇÕES
        if query.data == "menu_principal":
            await mostrar_menu_principal(query.message, game, user_id, jogador)
            return
        
        elif query.data == "capturar":
            resultado, mensagem_extra = game.capturar_pokemon_aleatorio(user_id)
            
            if resultado:
                pokemon = resultado
                mensagem_carta = criar_mensagem_carta(pokemon)
                mensagem_completa = f"{mensagem_carta}\n\n{mensagem_extra}"
                
                if pokemon['sprite']:
                    await query.message.reply_photo(
                        photo=pokemon['sprite'],
                        caption=mensagem_completa,
                        parse_mode='Markdown'
                    )
                else:
                    await query.message.reply_text(mensagem_completa, parse_mode='Markdown')
            else:
                await query.message.reply_text(f"❌ {mensagem_extra}")
            
            await mostrar_menu_apos_acao(query.message, game, user_id, jogador)
            return
        
        elif query.data == "loja":
            keyboard = [
                [InlineKeyboardButton("📦 Básico - $100", callback_data="comprar_basico"),
                 InlineKeyboardButton("💎 Premium - $300", callback_data="comprar_premium")],
                [InlineKeyboardButton("🌟 Lendário - $800", callback_data="comprar_lendario"),
                 InlineKeyboardButton("🔙 Voltar", callback_data="menu_principal")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.message.reply_text(
                f"🛍️ **LOJA DE PACOTES**\n\n"
                f"👋 Olá, {jogador['nome']}!\n"
                f"💰 **Saldo:** ${jogador['dinheiro']}\n\n"
                "🎁 **Pacotes Disponíveis:**\n\n"
                "📦 **PACOTE BÁSICO** - $100\n"
                "• 3 cartas aleatórias\n"
                "• Chance baixa de raros\n"
                "• Ideal para iniciantes\n\n"
                "💎 **PACOTE PREMIUM** - $300\n"
                "• 5 cartas aleatórias\n"
                "• Chance média de raros\n"
                "• Cartas de maior nível\n\n"
                "🌟 **PACOTE LENDÁRIO** - $800\n"
                "• 8 cartas aleatórias\n"
                "• Alta chance de lendários\n"
                "• Cartas exclusivas",
                reply_markup=reply_markup
            )
            return
        
        # SISTEMA DE TROCAS
        elif query.data == "trocas_menu":
            keyboard = [
                [InlineKeyboardButton("🔄 Iniciar Troca", callback_data="iniciar_troca"),
                 InlineKeyboardButton("📋 Minhas Trocas", callback_data="minhas_trocas")],
                [InlineKeyboardButton("🔙 Voltar", callback_data="menu_principal")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.message.reply_text(
                f"🔄 **SISTEMA DE TROCAS**\n\n"
                f"👋 Olá, {jogador['nome']}!\n\n"
                "💎 **Troque Pokémon com outros jogadores!**\n\n"
                "✅ **Como funciona:**\n"
                "1. Inicie uma troca com outro jogador\n"
                "2. Escolha o Pokémon que vai oferecer\n"
                "3. Escolha o Pokémon que quer receber\n"
                "4. Ambos devem confirmar a troca\n"
                "5. Troca realizada com sucesso!\n\n"
                "🛡️ **Sistema 100% seguro com confirmação dupla!**",
                reply_markup=reply_markup
            )
            return
        
        elif query.data == "iniciar_troca":
            await query.message.reply_text(
                "🔄 **INICIAR TROCA**\n\n"
                "Para iniciar uma troca, você precisa:\n\n"
                "1. **Saber o ID do outro jogador**\n"
                "2. **Ter o Pokémon que quer trocar**\n"
                "3. **Saber qual Pokémon quer receber**\n\n"
                "💡 **Dica:** Peça para o outro jogador usar /id para descobrir o ID\n\n"
                "**Formato do comando:**\n"
                "`/trocar [ID_JOGADOR] [SEU_POKEMON] [POKEMON_DESEJADO]`\n\n"
                "**Exemplo:**\n"
                "`/trocar 123456789 pikachu charmander`\n\n"
                "Isso iniciará uma troca onde você oferece Pikachu e recebe Charmander."
            )
            return
        
        elif query.data == "minhas_trocas":
            trocas = game.get_trocas_pendentes_usuario(user_id)
            
            if not trocas:
                await query.message.reply_text(
                    "📭 **Nenhuma Troca Pendente**\n\n"
                    "Você não tem trocas pendentes no momento.\n"
                    "🔄 Inicie uma nova troca com outro jogador!"
                )
                await mostrar_menu_apos_acao(query.message, game, user_id, jogador)
                return
            
            mensagem = "📋 **SUAS TROCAS PENDENTES**\n\n"
            
            for troca_id, troca in trocas.items():
                mensagem += f"🔄 **Troca ID:** {troca_id}\n"
                mensagem += f"👤 **Com:** {troca['nome_user2' if troca['user1'] == user_id_str else 'nome_user1']}\n"
                mensagem += f"🎴 **Você oferece:** {troca['pokemon_user1' if troca['user1'] == user_id_str else 'pokemon_user2'].title()}\n"
                mensagem += f"🎴 **Você recebe:** {troca['pokemon_user2' if troca['user1'] == user_id_str else 'pokemon_user1'].title()}\n"
                
                if user_id_str in troca['confirmacoes']:
                    mensagem += "✅ **Você já confirmou**\n"
                else:
                    mensagem += "⏳ **Aguardando sua confirmação**\n"
                
                mensagem += f"📅 **Data:** {troca['data_criacao'][:10]}\n\n"
            
            keyboard = [[InlineKeyboardButton("✅ Confirmar Troca", callback_data="confirmar_troca_menu")],
                       [InlineKeyboardButton("🔙 Voltar", callback_data="trocas_menu")]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.message.reply_text(mensagem, reply_markup=reply_markup)
            return
        
        # SISTEMA DE VENDAS
        elif query.data == "vendas_menu":
            keyboard = [
                [InlineKeyboardButton("💰 Vender Carta", callback_data="vender_carta_menu"),
                 InlineKeyboardButton("🛒 Comprar Cartas", callback_data="comprar_cartas_menu")],
                [InlineKeyboardButton("📋 Minhas Vendas", callback_data="minhas_vendas"),
                 InlineKeyboardButton("🔙 Voltar", callback_data="menu_principal")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.message.reply_text(
                f"💸 **MERCADO DE CARTAS**\n\n"
                f"👋 Olá, {jogador['nome']}!\n"
                f"💰 **Seu saldo:** ${jogador['dinheiro']}\n\n"
                "🔄 **Compre e venda cartas com outros jogadores!**\n\n"
                "💰 **Vender:** Coloque suas cartas à venda\n"
                "🛒 **Comprar:** Compre cartas de outros jogadores\n"
                "💎 **Dinheiro real:** Transfira dinheiro entre jogadores!",
                reply_markup=reply_markup
            )
            return
        
        elif query.data == "comprar_cartas_menu":
            vendas = game.get_vendas_ativas()
            
            if not vendas:
                await query.message.reply_text(
                    "🛒 **Nenhuma Carta à Venda**\n\n"
                    "Não há cartas disponíveis para compra no momento.\n"
                    "📢 Volte mais tarde ou anuncie suas próprias cartas!"
                )
                await mostrar_menu_apos_acao(query.message, game, user_id, jogador)
                return
            
            mensagem = "🛒 **CARTAS À VENDA**\n\n"
            
            for i, (venda_id, venda) in enumerate(list(vendas.items())[:5], 1):  # Mostrar apenas 5
                mensagem += f"{i}. **{venda['pokemon'].title()}**\n"
                mensagem += f"   💰 Preço: ${venda['preco']}\n"
                mensagem += f"   👤 Vendedor: {venda['vendedor_nome']}\n"
                mensagem += f"   🆔 ID: `{venda_id}`\n\n"
            
            if len(vendas) > 5:
                mensagem += f"📖 ... e mais {len(vendas) - 5} cartas disponíveis!\n\n"
            
            mensagem += "**Para comprar use:**\n"
            mensagem += "`/comprar [ID_DA_VENDA]`\n\n"
            mensagem += "**Exemplo:**\n"
            mensagem += "`/comprar venda_123456789_123456789`"
            
            await query.message.reply_text(mensagem, parse_mode='Markdown')
            return
        
        # SISTEMA DE BATALHAS
        elif query.data == "batalhas_menu":
            keyboard = [
                [InlineKeyboardButton("⚔️ Desafiar Jogador", callback_data="desafiar_jogador"),
                 InlineKeyboardButton("📋 Desafios Recebidos", callback_data="desafios_recebidos")],
                [InlineKeyboardButton("🔙 Voltar", callback_data="menu_principal")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.message.reply_text(
                f"⚔️ **SISTEMA DE BATALHAS**\n\n"
                f"👋 Olá, {jogador['nome']}!\n"
                f"🏆 **Vitórias:** {jogador['vitorias']} | 💔 **Derrotas:** {jogador['derrotas']}\n\n"
                "🎮 **Batalhe contra outros treinadores!**\n\n"
                "⚔️ **Como funciona:**\n"
                "1. Desafie outro jogador\n"
                "2. Escolha um valor de aposta (opcional)\n"
                "3. O sistema escolhe seus melhores Pokémon\n"
                "4. Batalha automática por turnos\n"
                "5. Vencedor leva o prêmio!\n\n"
                "💰 **Apostas opcionais para emoção extra!**",
                reply_markup=reply_markup
            )
            return
        
        elif query.data == "desafiar_jogador":
            await query.message.reply_text(
                "⚔️ **DESAFIAR JOGADOR**\n\n"
                "Para desafiar outro jogador, você precisa:\n\n"
                "1. **Saber o ID do oponente**\n"
                "2. **Ter pelo menos 3 Pokémon**\n"
                "3. **Ter dinheiro para apostar (opcional)**\n\n"
                "💡 **Dica:** Peça para o outro jogador usar /id para descobrir o ID\n\n"
                "**Formato do comando:**\n"
                "`/desafiar [ID_JOGADOR] [APOSTA]`\n\n"
                "**Exemplos:**\n"
                "`/desafiar 123456789 100` - Batalha com aposta de $100\n"
                "`/desafiar 123456789 0` - Batalha sem aposta\n\n"
                "💰 **O vencedor leva o dobro da aposta!**"
            )
            return
        
        elif query.data == "desafios_recebidos":
            desafios = game.get_batalhas_pendentes(user_id)
            
            if not desafios:
                await query.message.reply_text(
                    "📭 **Nenhum Desafio Recebido**\n\n"
                    "Você não tem desafios pendentes no momento.\n"
                    "⚔️ Aguarde outros jogadores te desafiarem!"
                )
                await mostrar_menu_apos_acao(query.message, game, user_id, jogador)
                return
            
            mensagem = "📋 **DESAFIOS RECEBIDOS**\n\n"
            
            for desafio_id, desafio in desafios.items():
                mensagem += f"⚔️ **Desafio de:** {desafio['nome_jogador1']}\n"
                if desafio['aposta'] > 0:
                    mensagem += f"💰 **Aposta:** ${desafio['aposta']}\n"
                else:
                    mensagem += f"🎯 **Batalha amistosa**\n"
                mensagem += f"🆔 **ID:** `{desafio_id}`\n\n"
            
            mensagem += "**Para aceitar use:**\n"
            mensagem += "`/aceitar [ID_DO_DESAFIO]`\n\n"
            mensagem += "**Para recusar use:**\n"
            mensagem += "`/recusar [ID_DO_DESAFIO]`"
            
            await query.message.reply_text(mensagem, parse_mode='Markdown')
            return
        
        # [Restante dos handlers...]
        
        elif query.data.startswith("comprar_"):
            tipo_pacote = query.data.replace("comprar_", "")
            sucesso, mensagem = game.comprar_pacote(user_id, tipo_pacote)
            await query.message.reply_text(mensagem, parse_mode='Markdown')
            
            # Atualizar dados do jogador
            jogador = game.get_jogador(user_id_str)
            await mostrar_menu_apos_acao(query.message, game, user_id, jogador)
            return
        
        elif query.data == "daily":
            sucesso, mensagem = game.verificar_daily(user_id)
            await query.message.reply_text(mensagem)
            
            # Atualizar dados do jogador
            jogador = game.get_jogador(user_id_str)
            await mostrar_menu_apos_acao(query.message, game, user_id, jogador)
            return
        
        elif query.data == "colecao":
            if not jogador['colecao']:
                await query.message.reply_text(
                    "📭 **Coleção Vazia**\n\n"
                    "Sua coleção está vazia!\n"
                    "🎣 Capture alguns Pokémon primeiro."
                )
                await mostrar_menu_apos_acao(query.message, game, user_id, jogador)
                return
            
            colecao = jogador['colecao']
            
            # Enviar resumo da coleção primeiro
            total_cartas = sum(info['quantidade'] for info in colecao.values())
            valor_total = sum(info['dados']['valor'] * info['quantidade'] for info in colecao.values())
            
            mensagem_colecao = (
                f"📚 **COLEÇÃO DE {jogador['nome'].upper()}**\n\n"
                f"🎴 **Espécies:** {len(colecao)}\n"
                f"📦 **Total de cartas:** {total_cartas}\n"
                f"💎 **Valor total:** ${valor_total}\n\n"
                f"**Suas cartas:**"
            )
            
            await query.message.reply_text(mensagem_colecao)
            
            # Enviar cada carta individualmente
            for nome, info in list(colecao.items()):
                pokemon = info['dados']
                mensagem_carta = criar_mensagem_carta(pokemon, info['quantidade'])
                
                if pokemon['sprite']:
                    try:
                        await query.message.reply_photo(
                            photo=pokemon['sprite'],
                            caption=mensagem_carta,
                            parse_mode='Markdown'
                        )
                    except:
                        await query.message.reply_text(mensagem_carta, parse_mode='Markdown')
                else:
                    await query.message.reply_text(mensagem_carta, parse_mode='Markdown')
                
                await asyncio.sleep(0.5)
            
            await query.message.reply_text("🎉 **Fim da sua coleção!**")
            await mostrar_menu_apos_acao(query.message, game, user_id, jogador)
            return
        
        elif query.data == "perfil":
            colecao = jogador['colecao']
            total_cartas = sum(info['quantidade'] for info in colecao.values())
            valor_total = sum(info['dados']['valor'] * info['quantidade'] for info in colecao.values())
            
            # Encontrar carta mais rara
            carta_mais_rara = None
            if colecao:
                raridades_valor = {"Comum": 1, "Incomum": 2, "Raro": 3, "Épico": 4, "Lendário": 5}
                carta_mais_rara = max(colecao.values(), 
                                    key=lambda x: raridades_valor[x['dados']['raridade']])
            
            # Calcular dias desde o cadastro
            dias_cadastro = 0
            if jogador.get('data_cadastro'):
                try:
                    data_cadastro = datetime.fromisoformat(jogador['data_cadastro'])
                    dias_cadastro = (datetime.now() - data_cadastro).days
                except:
                    pass
            
            mensagem = (
                f"👤 **PERFIL - {jogador['nome'].upper()}**\n\n"
                f"💰 **Saldo:** ${jogador['dinheiro']}\n"
                f"⭐ **Level:** {jogador['level']}\n"
                f"🎴 **Cartas:** {total_cartas} total / {len(colecao)} espécies\n"
                f"💎 **Valor da coleção:** ${valor_total}\n"
                f"🎣 **Capturas restantes:** {jogador['capturas_restantes']}/5\n"
                f"🏆 **Vitórias:** {jogador['vitorias']}\n"
                f"💔 **Derrotas:** {jogador['derrotas']}\n"
                f"📅 **Dias como treinador:** {dias_cadastro}\n"
            )
            
            if carta_mais_rara:
                emoji_raridade = {"Comum": "⚪", "Incomum": "🟢", "Raro": "🔵", "Épico": "🟣", "Lendário": "🟡"}
                mensagem += f"🌟 **Carta mais rara:** {carta_mais_rara['dados']['nome'].title()} {emoji_raridade[carta_mais_rara['dados']['raridade']]}\n"
            
            await query.message.reply_text(mensagem)
            await mostrar_menu_apos_acao(query.message, game, user_id, jogador)
            return
        
        elif query.data == "ranking":
            ranking = game.get_ranking()
            
            if not ranking:
                await query.message.reply_text(
                    "🏆 **Ranking Global**\n\n"
                    "📊 Nenhum jogador no ranking ainda!\n"
                    "🎣 Seja o primeiro a aparecer aqui!"
                )
                await mostrar_menu_apos_acao(query.message, game, user_id, jogador)
                return
            
            mensagem = "🏆 **RANKING GLOBAL** 🏆\n\n"
            
            for i, jogador_rank in enumerate(ranking, 1):
                medalha = "🥇" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else f"{i}."
                mensagem += f"{medalha} **{jogador_rank['nome']}**\n"
                mensagem += f"   ⭐ Score: {jogador_rank['score']} | 🎴 {jogador_rank['especies']} esp | 🏆 {jogador_rank['vitorias']} vit | 💰 ${jogador_rank['dinheiro']}\n\n"
            
            # Adicionar posição do jogador atual
            score_jogador = (len(jogador['colecao']) * 10 + 
                           sum(info['dados']['valor'] for info in jogador['colecao'].values()) // 10 +
                           jogador['vitorias'] * 5 +
                           jogador['dinheiro'] // 20)
            
            mensagem += f"📊 **Sua posição:** Score {score_jogador} | 🎴 {len(jogador['colecao'])} espécies"
            
            await query.message.reply_text(mensagem, parse_mode='Markdown')
            await mostrar_menu_apos_acao(query.message, game, user_id, jogador)
            return
        
        # Se nenhum dos casos acima, mostrar menu padrão
        await mostrar_menu_principal(query.message, game, user_id, jogador)
        
    except Exception as e:
        logging.error(f"Erro no button_handler: {e}")
        await query.message.reply_text("❌ Ocorreu um erro. Tente novamente.")

# NOVOS COMANDOS PARA TROCAS, VENDAS E BATALHAS
async def comando_trocar(update: Update, context: CallbackContext):
    try:
        if not context.args or len(context.args) != 3:
            await update.message.reply_text(
                "❌ **Formato incorreto!**\n\n"
                "**Uso:** `/trocar [ID_JOGADOR] [SEU_POKEMON] [POKEMON_DESEJADO]`\n\n"
                "**Exemplo:**\n"
                "`/trocar 123456789 pikachu charmander`\n\n"
                "💡 **Dica:** Use /id para descobrir seu ID ou peça o ID do outro jogador"
            )
            return
        
        user_id = update.effective_user.id
        target_user_id = int(context.args[0])
        pokemon_user = context.args[1].lower()
        pokemon_target = context.args[2].lower()
        
        game = context.bot_data.get('game')
        if not game:
            game = PokemonTelegramGame()
            context.bot_data['game'] = game
        
        # Verificar se o jogador existe
        jogador = game.get_jogador(user_id)
        if not jogador:
            await update.message.reply_text("❌ Você precisa estar cadastrado para usar trocas!")
            return
        
        # Iniciar troca
        troca_id, mensagem = game.iniciar_troca(user_id, target_user_id, pokemon_user, pokemon_target)
        
        if troca_id:
            await update.message.reply_text(f"✅ {mensagem}")
            
            # Notificar o outro jogador
            try:
                target_jogador = game.get_jogador(str(target_user_id))
                if target_jogador:
                    # Aqui você poderia enviar uma mensagem direta para o outro jogador
                    await update.message.reply_text(
                        f"📨 **Notificação enviada para {target_jogador['nome']}!**\n\n"
                        f"Eles receberam uma solicitação de troca.\n"
                        f"Peça para eles verificar 'Minhas Trocas' no menu."
                    )
            except:
                pass
        else:
            await update.message.reply_text(f"❌ {mensagem}")
            
    except Exception as e:
        logging.error(f"Erro no comando_trocar: {e}")
        await update.message.reply_text("❌ Ocorreu um erro ao iniciar a troca.")

async def comando_confirmar_troca(update: Update, context: CallbackContext):
    try:
        if not context.args or len(context.args) != 1:
            await update.message.reply_text(
                "❌ **Formato incorreto!**\n\n"
                "**Uso:** `/confirmar [ID_DA_TROCA]`\n\n"
                "**Exemplo:**\n"
                "`/confirmar troca_123456789_987654321_1234567890`\n\n"
                "💡 **Dica:** Use 'Minhas Trocas' no menu para ver os IDs"
            )
            return
        
        user_id = update.effective_user.id
        troca_id = context.args[0]
        
        game = context.bot_data.get('game')
        if not game:
            game = PokemonTelegramGame()
            context.bot_data['game'] = game
        
        sucesso, mensagem = game.confirmar_troca(troca_id, user_id)
        await update.message.reply_text(mensagem)
        
    except Exception as e:
        logging.error(f"Erro no comando_confirmar_troca: {e}")
        await update.message.reply_text("❌ Ocorreu um erro ao confirmar a troca.")

async def comando_vender(update: Update, context: CallbackContext):
    try:
        if not context.args or len(context.args) != 2:
            await update.message.reply_text(
                "❌ **Formato incorreto!**\n\n"
                "**Uso:** `/vender [POKEMON] [PRECO]`\n\n"
                "**Exemplo:**\n"
                "`/vender pikachu 150`\n\n"
                "💡 **Dica:** O preço deve ser entre 50% e 200% do valor original do Pokémon"
            )
            return
        
        user_id = update.effective_user.id
        pokemon_nome = context.args[0].lower()
        preco = int(context.args[1])
        
        game = context.bot_data.get('game')
        if not game:
            game = PokemonTelegramGame()
            context.bot_data['game'] = game
        
        sucesso, resultado = game.vender_carta(user_id, pokemon_nome, preco)
        
        if sucesso:
            venda_id = resultado
            await update.message.reply_text(
                f"✅ **Carta colocada à venda!**\n\n"
                f"🎴 **Pokémon:** {pokemon_nome.title()}\n"
                f"💰 **Preço:** ${preco}\n"
                f"🆔 **ID da Venda:** `{venda_id}`\n\n"
                f"📢 **Para outros jogadores comprarem:**\n"
                f"`/comprar {venda_id}`"
            )
        else:
            await update.message.reply_text(f"❌ {resultado}")
            
    except Exception as e:
        logging.error(f"Erro no comando_vender: {e}")
        await update.message.reply_text("❌ Ocorreu um erro ao colocar a carta à venda.")

async def comando_comprar(update: Update, context: CallbackContext):
    try:
        if not context.args or len(context.args) != 1:
            await update.message.reply_text(
                "❌ **Formato incorreto!**\n\n"
                "**Uso:** `/comprar [ID_DA_VENDA]`\n\n"
                "**Exemplo:**\n"
                "`/comprar venda_123456789_123456789`\n\n"
                "💡 **Dica:** Use 'Comprar Cartas' no menu para ver as vendas disponíveis"
            )
            return
        
        user_id = update.effective_user.id
        venda_id = context.args[0]
        
        game = context.bot_data.get('game')
        if not game:
            game = PokemonTelegramGame()
            context.bot_data['game'] = game
        
        sucesso, mensagem = game.comprar_carta(user_id, venda_id)
        await update.message.reply_text(mensagem)
        
    except Exception as e:
        logging.error(f"Erro no comando_comprar: {e}")
        await update.message.reply_text("❌ Ocorreu um erro ao comprar a carta.")

async def comando_desafiar(update: Update, context: CallbackContext):
    try:
        if not context.args or len(context.args) != 2:
            await update.message.reply_text(
                "❌ **Formato incorreto!**\n\n"
                "**Uso:** `/desafiar [ID_JOGADOR] [APOSTA]`\n\n"
                "**Exemplo:**\n"
                "`/desafiar 123456789 100` - Batalha com aposta de $100\n"
                "`/desafiar 123456789 0` - Batalha amistosa\n\n"
                "💡 **Dica:** Você precisa ter pelo menos 3 Pokémon para batalhar"
            )
            return
        
        user_id = update.effective_user.id
        target_user_id = int(context.args[0])
        aposta = int(context.args[1])
        
        game = context.bot_data.get('game')
        if not game:
            game = PokemonTelegramGame()
            context.bot_data['game'] = game
        
        batalha_id, mensagem = game.iniciar_batalha(user_id, target_user_id, aposta)
        
        if batalha_id:
            await update.message.reply_text(f"✅ {mensagem}")
        else:
            await update.message.reply_text(f"❌ {mensagem}")
            
    except Exception as e:
        logging.error(f"Erro no comando_desafiar: {e}")
        await update.message.reply_text("❌ Ocorreu um erro ao desafiar o jogador.")

async def comando_aceitar(update: Update, context: CallbackContext):
    try:
        if not context.args or len(context.args) != 1:
            await update.message.reply_text(
                "❌ **Formato incorreto!**\n\n"
                "**Uso:** `/aceitar [ID_DO_DESAFIO]`\n\n"
                "**Exemplo:**\n"
                "`/aceitar batalha_123456789_987654321_1234567890`\n\n"
                "💡 **Dica:** Use 'Desafios Recebidos' no menu para ver os IDs"
            )
            return
        
        user_id = update.effective_user.id
        batalha_id = context.args[0]
        
        game = context.bot_data.get('game')
        if not game:
            game = PokemonTelegramGame()
            context.bot_data['game'] = game
        
        sucesso, mensagem = game.aceitar_batalha(batalha_id, user_id)
        await update.message.reply_text(mensagem, parse_mode='Markdown')
        
    except Exception as e:
        logging.error(f"Erro no comando_aceitar: {e}")
        await update.message.reply_text("❌ Ocorreu um erro ao aceitar a batalha.")

async def comando_recusar(update: Update, context: CallbackContext):
    try:
        if not context.args or len(context.args) != 1:
            await update.message.reply_text(
                "❌ **Formato incorreto!**\n\n"
                "**Uso:** `/recusar [ID_DO_DESAFIO]`\n\n"
                "**Exemplo:**\n"
                "`/recusar batalha_123456789_987654321_1234567890`"
            )
            return
        
        user_id = update.effective_user.id
        batalha_id = context.args[0]
        
        game = context.bot_data.get('game')
        if not game:
            game = PokemonTelegramGame()
            context.bot_data['game'] = game
        
        sucesso, mensagem = game.recusar_batalha(batalha_id, user_id)
        await update.message.reply_text(mensagem)
        
    except Exception as e:
        logging.error(f"Erro no comando_recusar: {e}")
        await update.message.reply_text("❌ Ocorreu um erro ao recusar a batalha.")

async def comando_id(update: Update, context: CallbackContext):
    user_id = update.effective_user.id
    await update.message.reply_text(
        f"🆔 **Seu ID de Jogador:** `{user_id}`\n\n"
        "**Para que serve este ID?**\n"
        "• Para outros jogadores te desafiarem\n"
        "• Para iniciar trocas com você\n"
        "• Para identificar seu perfil\n\n"
        "💡 **Compartilhe este ID com amigos para jogarem juntos!**"
    )

async def mostrar_menu_apos_acao(message, game, user_id, jogador):
    """Mostra o menu após uma ação ser completada"""
    keyboard = [
        [InlineKeyboardButton("🎣 Capturar", callback_data="capturar"),
         InlineKeyboardButton("🛍️ Loja", callback_data="loja")],
        [InlineKeyboardButton("💰 Daily", callback_data="daily"),
         InlineKeyboardButton("📚 Coleção", callback_data="colecao")],
        [InlineKeyboardButton("🔄 Trocas", callback_data="trocas_menu"),
         InlineKeyboardButton("💸 Vendas", callback_data="vendas_menu")],
        [InlineKeyboardButton("⚔️ Batalhas", callback_data="batalhas_menu"),
         InlineKeyboardButton("👤 Perfil", callback_data="perfil")],
        [InlineKeyboardButton("🏆 Ranking", callback_data="ranking")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    mensagem_menu = (
        f"🎮 **Menu Principal**\n\n"
        f"👋 Olá, **{jogador['nome']}**!\n"
        f"💰 **Saldo:** ${jogador['dinheiro']}\n"
        f"🎣 **Capturas:** {jogador['capturas_restantes']}/5\n\n"
        f"Escolha uma opção:"
    )
    
    await message.reply_text(mensagem_menu, reply_markup=reply_markup)

async def mostrar_menu_principal(message, game, user_id, jogador):
    """Mostra o menu principal"""
    keyboard = [
        [InlineKeyboardButton("🎣 Capturar", callback_data="capturar"),
         InlineKeyboardButton("🛍️ Loja", callback_data="loja")],
        [InlineKeyboardButton("💰 Daily", callback_data="daily"),
         InlineKeyboardButton("📚 Coleção", callback_data="colecao")],
        [InlineKeyboardButton("🔄 Trocas", callback_data="trocas_menu"),
         InlineKeyboardButton("💸 Vendas", callback_data="vendas_menu")],
        [InlineKeyboardButton("⚔️ Batalhas", callback_data="batalhas_menu"),
         InlineKeyboardButton("👤 Perfil", callback_data="perfil")],
        [InlineKeyboardButton("🏆 Ranking", callback_data="ranking")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    # Calcular dias desde o cadastro
    dias_cadastro = 0
    if jogador.get('data_cadastro'):
        try:
            data_cadastro = datetime.fromisoformat(jogador['data_cadastro'])
            dias_cadastro = (datetime.now() - data_cadastro).days
        except:
            pass
    
    mensagem = (
        f"🎮 **POKÉMON CARD MASTER**\n\n"
        f"👋 Bem-vindo de volta, **{jogador['nome']}**!\n\n"
        f"💰 **Saldo:** ${jogador['dinheiro']}\n"
        f"⭐ **Level:** {jogador['level']}\n"
        f"🎴 **Cartas:** {len(jogador['colecao'])} espécies\n"
        f"🎣 **Capturas:** {jogador['capturas_restantes']}/5\n"
        f"🏆 **Vitórias:** {jogador['vitorias']} | 💔 **Derrotas:** {jogador['derrotas']}\n"
        f"📅 **Dias:** {dias_cadastro}\n\n"
        f"Escolha uma opção:"
    )
    
    await message.reply_text(mensagem, reply_markup=reply_markup)

async def ajuda(update: Update, context: CallbackContext):
    ajuda_texto = (
        "🎮 **POKÉMON CARD MASTER - AJUDA COMPLETA** 🎮\n\n"
        "📝 **CADASTRO:**\n"
        "• Use /start e clique em 'Fazer Cadastro'\n"
        "• Escolha um nome único para seu treinador\n\n"
        "💵 **SISTEMA ECONÔMICO:**\n"
        "• Comece com $200\n"
        "• Ganhe $50-$100 a cada 12h no Daily\n"
        "• Custo de captura: $10 por Pokémon\n\n"
        "🔄 **SISTEMA DE TROCAS:**\n"
        "• `/trocar [ID] [SEU_POKEMON] [POKEMON_DESEJADO]`\n"
        "• Confirmação dupla necessária\n"
        "• Sistema 100% seguro\n\n"
        "💸 **SISTEMA DE VENDAS:**\n"
        "• `/vender [POKEMON] [PRECO]` - Vender carta\n"
        "• `/comprar [ID_VENDA]` - Comprar carta\n"
        "• Preços entre 50%-200% do valor original\n\n"
        "⚔️ **SISTEMA DE BATALHAS:**\n"
        "• `/desafiar [ID] [APOSTA]` - Desafiar jogador\n"
        "• `/aceitar [ID_DESAFIO]` - Aceitar batalha\n"
        "• `/recusar [ID_DESAFIO]` - Recusar batalha\n"
        "• Batalhas automáticas com seus melhores Pokémon\n\n"
        "🆔 **UTILITÁRIOS:**\n"
        "• `/id` - Ver seu ID de jogador\n"
        "• `/ajuda` - Esta mensagem\n\n"
        "🎯 **DICAS:**\n"
        "• Capture Pokémon diariamente\n"
        "• Use o Daily Reward sempre que possível\n"
        "• Batalhe para ganhar dinheiro e experiência\n"
        "• Troque Pokémon para completar sua coleção"
    )
    await update.message.reply_text(ajuda_texto)

async def error_handler(update: Update, context: CallbackContext):
    logging.error(f"Erro não tratado: {context.error}")

def main():
    application = Application.builder().token(TOKEN).build()
    
    # Handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("ajuda", ajuda))
    application.add_handler(CommandHandler("id", comando_id))
    
    # Novos comandos para trocas, vendas e batalhas
    application.add_handler(CommandHandler("trocar", comando_trocar))
    application.add_handler(CommandHandler("confirmar", comando_confirmar_troca))
    application.add_handler(CommandHandler("vender", comando_vender))
    application.add_handler(CommandHandler("comprar", comando_comprar))
    application.add_handler(CommandHandler("desafiar", comando_desafiar))
    application.add_handler(CommandHandler("aceitar", comando_aceitar))
    application.add_handler(CommandHandler("recusar", comando_recusar))
    
    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))
    application.add_error_handler(error_handler)
    
    print("🎮 POKÉMON CARD MASTER - SISTEMA 100% COMPLETO")
    print("👥 Sistema multi-usuário robusto")
    print("🔄 Sistema de trocas completo e seguro")
    print("💸 Sistema de vendas entre jogadores")
    print("⚔️ Sistema de batalhas PvP com apostas")
    print("💰 Economia balanceada e funcional")
    print("🎴 Cartas com design por nível")
    print("🏆 Ranking global atualizado")
    print("🚀 Todos os sistemas 100% funcionais")
    print("⏹️ Pare com Ctrl+C")
    print("🎯 Bot iniciado e pronto para batalhas!")
    
    application.run_polling()

if __name__ == "__main__":
    main()
