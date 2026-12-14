"""Painel alternativo: coleta HTTP com trabalhadores e processamento MFE existente."""

import argparse
import os
from queue import Empty, Queue
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk
import sys

from sici.processamento import atualizador_MFE
from sici.configuracao import config_manager
from sici.extracao import fluxo_http
from sici.cruzamentos import match_lideres


def iniciar():
    config_manager.garantir_config_existe()
    root = tk.Tk()
    root.title("Robô SICI HTTP - Prefeitura do Rio")
    root.geometry("450x500")
    root.resizable(False, False)

    tk.Label(root, text="Painel de Controle SICI HTTP", font=("Arial", 14, "bold")).pack(pady=(15, 5))
    tk.Label(root, text="Extração de Dados", font=("Arial", 10, "bold"), fg="#555").pack(pady=(5, 0))
    botoes = []
    fila = Queue()
    estado = {"inicio": None, "total": 0, "concluidos": set(), "tentativas": 0, "rodada": 0}

    def status(mensagem, cor="blue"):
        lbl_status.config(text=f"Status: {mensagem}", fg=cor)

    def executar_raspagem():
        for botao in botoes:
            botao.config(state=tk.DISABLED)
        status("Raspando o SICI por HTTP... Aguarde.")
        estado.update(inicio=time.monotonic(), total=0, concluidos=set(), tentativas=0, rodada=0)
        barra["value"] = 0
        lbl_progresso.config(text="Conectando ao portal SICI...")

        def tarefa():
            try:
                df, arquivo = fluxo_http.coletar_extracao_http(progresso=fila.put)
            except (Exception, KeyboardInterrupt) as exc:
                fila.put({"evento": "resultado_erro", "mensagem": str(exc)})
            else:
                fila.put({"evento": "resultado_sucesso", "df": df, "arquivo": arquivo})

        threading.Thread(target=tarefa, daemon=True).start()

    def atualizar_progresso():
        while True:
            try:
                evento = fila.get_nowait()
            except Empty:
                break
            tipo = evento["evento"]
            if tipo == "descoberta_fim":
                estado["total"] = evento["total_orgaos"]
                barra["maximum"] = estado["total"]
            elif tipo == "rodada_inicio":
                estado["rodada"] = evento["rodada"]
            elif tipo == "orgao":
                estado["tentativas"] += 1
                if evento["status"] == "concluida":
                    estado["concluidos"].add(evento["orgao"])
                    barra["value"] = len(estado["concluidos"])
                lbl_ultimo.config(
                    text=f"Último órgão: {evento['orgao']} — {evento['status']} "
                         f"({evento['segundos_coleta']:.1f}s, {evento['requisicoes']} requisições)"
                )
            elif tipo == "atividade":
                lbl_ultimo.config(
                    text=f"Em andamento: {evento['orgao']} — {evento['etapa']} "
                         f"({evento['requisicoes']} requisições; última: {evento['segundos_requisicao']:.1f}s)"
                )
            elif tipo == "resultado_erro":
                estado["inicio"] = None
                finalizar_erro(evento["mensagem"])
            elif tipo == "resultado_sucesso":
                estado["inicio"] = None
                finalizar_coleta(evento["df"], evento["arquivo"])

        if estado["inicio"] is not None:
            minutos, segundos = divmod(int(time.monotonic() - estado["inicio"]), 60)
            total = estado["total"]
            lbl_progresso.config(
                text=f"Concluídos: {len(estado['concluidos'])}/{total or '?'} órgãos  |  "
                     f"Rodada: {estado['rodada'] or '-'}  |  "
                     f"Tentativas: {estado['tentativas']}  |  Tempo: {minutos:02d}:{segundos:02d}"
            )
        root.after(200, atualizar_progresso)

    def finalizar_erro(erro):
        status("Erro na coleta HTTP. MFE não atualizado.", "red")
        messagebox.showerror("Erro na extração SICI", f"Não foi possível concluir a coleta HTTP:\n{erro}")
        habilitar_botoes()

    def habilitar_botoes():
        for botao in botoes:
            botao.config(state=tk.NORMAL)

    def finalizar_coleta(df, arquivo):
        try:
            status("Raspagem concluída.", "green")
            messagebox.showinfo(
                "Raspagem Concluída",
                f"Extração HTTP concluída!\n\nArquivo gerado: {arquivo}\n"
                f"Total de registros extraídos: {len(df)}\n"
                "Clique em OK para iniciar a conferência e atualização da planilha MFE.",
            )
            if messagebox.askyesno(
                "Etapa 2: Atualização MFE",
                "Deseja usar os dados recém-extraídos para ATUALIZAR a planilha MFE agora?",
            ):
                atualizador_MFE.atualizar_planilha_mfe(df, classificacao_http=True)
            if messagebox.askyesno(
                "Etapa 3: Match de Líderes",
                "Deseja usar os dados recém-extraídos para CRUZAR LÍDERES (Minibios) agora?",
            ):
                match_lideres.cruzar_planilhas(df)
            status("Processo finalizado!", "green")
        except Exception as exc:
            status("Erro durante o processamento.", "red")
            messagebox.showerror("Erro no processamento", str(exc))
        finally:
            habilitar_botoes()

    def somente_mfe():
        arquivo = atualizador_MFE.selecionar_arquivo_sici_interface()
        if arquivo:
            status("Atualizando Planilha MFE...")
            atualizador_MFE.atualizar_planilha_mfe(arquivo, classificacao_http=True)
            status("Atualização MFE concluída!", "green")
        else:
            status("Operação cancelada.", "orange")

    def somente_lideres(tarefa):
        arquivo = match_lideres.selecionar_arquivo_sici()
        if arquivo:
            status("Cruzando dados de Líderes...")
            sucesso = match_lideres.cruzar_planilhas(arquivo, tarefa)
            status("Cruzamento concluído!" if sucesso else "Operação com erro ou cancelada.",
                   "green" if sucesso else "red")
        else:
            status("Operação cancelada.", "orange")

    def editar_config():
        config_manager.garantir_config_existe()
        try:
            os.startfile(config_manager.CONFIG_FILE)
        except OSError as exc:
            messagebox.showerror("Erro", f"Não foi possível abrir o arquivo config.txt:\n{exc}")

    def botao(texto, comando, **opcoes):
        item = tk.Button(root, text=texto, command=comando, **opcoes)
        item.pack(pady=5)
        botoes.append(item)

    botao("1. Iniciar Raspagem Web (SICI HTTP)", executar_raspagem,
          font=("Arial", 11, "bold"), bg="#e1f5fe", width=40, height=2)
    tk.Label(root, text="Rotinas Offline (Usar Excel já existente)",
             font=("Arial", 10, "bold"), fg="#555").pack(pady=(15, 0))
    botao("2. Somente Atualizar MFE", somente_mfe,
          font=("Arial", 10), bg="#f1f8e9", width=45)
    botao("3. Somente Contabilizar Líderes Cariocas (Minibios)", lambda: somente_lideres("PLC"),
          font=("Arial", 10), bg="#fff3e0", width=45)
    botao("4. Somente Contabilizar Liderança Feminina", lambda: somente_lideres("PRLF"),
          font=("Arial", 10), bg="#ffc4dd", width=45)
    botao("⚙️ Editar Configurações Gerais (config.txt)", editar_config,
          font=("Arial", 9), fg="#333", bg="#f5f5f5", width=45)
    lbl_status = tk.Label(root, text="Status: Aguardando comando...",
                          font=("Arial", 9, "italic"), fg="gray")
    lbl_status.pack(pady=(10, 0))
    lbl_progresso = tk.Label(root, text="Progresso: aguardando extração.", font=("Arial", 9))
    lbl_progresso.pack(pady=(4, 0))
    barra = ttk.Progressbar(root, orient="horizontal", mode="determinate", length=380)
    barra.pack(pady=(4, 0))
    lbl_ultimo = tk.Label(root, text="", font=("Arial", 8), wraplength=420)
    lbl_ultimo.pack(pady=(4, 0))
    atualizar_progresso()
    root.mainloop()


def main():
    if "--diagnostico-http" in sys.argv:
        parser = argparse.ArgumentParser(description="Coleta HTTP sem interface para comparar o executável e o terminal")
        parser.add_argument("--diagnostico-http", action="store_true")
        parser.add_argument("--orgao", help="Órgão para uma coleta curta de diagnóstico (ex.: GBP)")
        args = parser.parse_args()
        fluxo_http.coletar_extracao_http(orgao=args.orgao)
    else:
        iniciar()


if __name__ == "__main__":
    main()
