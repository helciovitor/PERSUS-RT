from __future__ import annotations

import asyncio
import sys
from collections import defaultdict
from pathlib import Path

# Configurações: altere apenas se necessário.
PASTA = Path(__file__).resolve().parent
TAMANHO_LOTE = 50_000
SEPARADOR_CSV = ";"  # Facilita a abertura no Excel em português (Brasil).
COLUNA_ORIGEM = "ARQUIVO_DBC"


def localizar_arquivos() -> dict[str, list[Path]]:
    """Localiza DBCs nesta pasta e agrupa pelo prefixo de dois caracteres."""
    grupos: dict[str, list[Path]] = defaultdict(list)
    for arquivo in PASTA.iterdir():
        if arquivo.is_file() and arquivo.suffix.lower() == ".dbc":
            prefixo = arquivo.stem[:2].upper()
            if len(prefixo) == 2:
                grupos[prefixo].append(arquivo)

    for arquivos in grupos.values():
        arquivos.sort(key=lambda p: p.name.upper())
    return dict(sorted(grupos.items()))


async def converter_grupo(prefixo: str, arquivos: list[Path]) -> tuple[Path | None, int]:
    """Converte os DBCs em blocos e grava um CSV por grupo."""
    from pysus.api.extensions import ExtensionFactory

    destino = PASTA / f"SIA_{prefixo}_unificado.csv"
    temporario = PASTA / f"SIA_{prefixo}_unificado.tmp.csv"
    temporario.unlink(missing_ok=True)

    colunas_base: list[str] | None = None
    cabecalho_gravado = False
    total_linhas = 0

    try:
        with temporario.open("w", encoding="utf-8-sig", newline="") as saida:
            for indice, arquivo in enumerate(arquivos, start=1):
                print(f"  [{indice}/{len(arquivos)}] Lendo {arquivo.name}...")
                ext = await ExtensionFactory.instantiate(arquivo)
                linhas_arquivo = 0

                async for bloco in ext.stream(chunk_size=TAMANHO_LOTE):
                    if bloco is None or bloco.empty:
                        continue

                    colunas = list(bloco.columns)
                    if colunas_base is None:
                        colunas_base = colunas
                        if COLUNA_ORIGEM in colunas_base:
                            raise ValueError(
                                f"A base já contém a coluna {COLUNA_ORIGEM}. "
                                "Altere COLUNA_ORIGEM no início do script."
                            )
                    elif set(colunas) != set(colunas_base):
                        faltantes = sorted(set(colunas_base) - set(colunas))
                        extras = sorted(set(colunas) - set(colunas_base))
                        raise ValueError(
                            f"Estrutura de colunas diferente em {arquivo.name}. "
                            f"Colunas ausentes: {faltantes or 'nenhuma'}; "
                            f"colunas adicionais: {extras or 'nenhuma'}. "
                            "O grupo foi interrompido para evitar perda ou desalinhamento de dados."
                        )

                    bloco = bloco.reindex(columns=colunas_base).copy()
                    bloco[COLUNA_ORIGEM] = arquivo.name
                    bloco.to_csv(
                        saida,
                        sep=SEPARADOR_CSV,
                        index=False,
                        header=not cabecalho_gravado,
                        lineterminator="\n",
                    )
                    cabecalho_gravado = True
                    linhas_arquivo += len(bloco)
                    total_linhas += len(bloco)

                print(f"      {linhas_arquivo:,} registros")

        if not cabecalho_gravado:
            temporario.unlink(missing_ok=True)
            print(f"  Nenhum registro encontrado para o grupo {prefixo}.")
            return None, 0

        temporario.replace(destino)
        return destino, total_linhas

    except Exception:
        temporario.unlink(missing_ok=True)
        raise


async def main() -> None:
    print("=" * 62)
    print("CONVERSOR E UNIFICADOR DE ARQUIVOS DBC — SIA-SUS")
    print("=" * 62)

    grupos = localizar_arquivos()
    if not grupos:
        print(f"\nNenhum arquivo .dbc foi encontrado em:\n{PASTA}")
        print("Copie os arquivos .dbc para esta pasta e execute novamente.")
        return

    print(f"\nArquivos encontrados: {sum(map(len, grupos.values()))}")
    for prefixo, arquivos in grupos.items():
        print(f"  Grupo {prefixo}: {len(arquivos)} arquivo(s)")

    print("\nIniciando conversão...\n")
    sucessos = 0
    falhas = 0

    for prefixo, arquivos in grupos.items():
        print(f"\nGRUPO {prefixo}")
        try:
            destino, linhas = await converter_grupo(prefixo, arquivos)
            if destino:
                sucessos += 1
                print(f"  CONCLUÍDO: {destino.name}")
                print(f"  Total: {linhas:,} registros")
        except Exception as erro:
            falhas += 1
            print(f"  ERRO no grupo {prefixo}: {erro}")
            print("  Nenhum CSV final foi gerado para este grupo.")

    print("\n" + "=" * 62)
    print(f"Finalizado. Grupos concluídos: {sucessos} | Grupos com erro: {falhas}")
    print(f"Pasta de saída: {PASTA}")
    print("CSV em UTF-8 com BOM e separador ponto e vírgula.")
    print("=" * 62)


if __name__ == "__main__":
    if not ((3, 11) <= sys.version_info[:2] < (3, 15)):
        print("VERSÃO DO PYTHON INCOMPATÍVEL")
        print("Este pacote requer Python 3.11, 3.12, 3.13 ou 3.14.")
        print(f"Versão detectada: {sys.version.split()[0]}")
        print("Instale o Python 3.14 e execute pelo arquivo .BAT corrigido.")
        input("Pressione Enter para fechar...")
        raise SystemExit(1)

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nOperação interrompida pelo usuário.")
    except ImportError as erro:
        print(f"\nNão foi possível importar o PySUS: {erro}")
        print("Execute novamente o arquivo EXECUTAR_NO_WINDOWS.bat para instalar as dependências.")
        raise SystemExit(1)
    finally:
        if sys.platform == "win32":
            input("\nPressione Enter para fechar esta janela...")
