package com.strategifood.cliente;

import com.strategifood.financeiro.Extrato;
import com.strategifood.financeiro.FinanceiroService;
import com.strategifood.financeiro.FinanceiroService_Service;
import com.strategifood.financeiro.Lancamento;
import com.strategifood.financeiro.Recibo;
import jakarta.xml.ws.soap.SOAPFaultException;

import javax.xml.datatype.DatatypeFactory;
import javax.xml.datatype.XMLGregorianCalendar;
import java.math.BigInteger;
import java.time.LocalDate;

/**
 * Roteiro de demonstração: um cliente Java consumindo o serviço SOAP financeiro,
 * que é implementado em Python (Django + Spyne). As classes FinanceiroService,
 * Recibo, Extrato e Lancamento foram geradas pelo wsimport a partir do WSDL.
 *
 * Uso: mvn -q compile exec:java                      (sem emitir recibo)
 *      mvn -q compile exec:java -Dexec.args="5"      (emite o recibo da venda confirmada 5)
 */
public class Main {

    private static final BigInteger USUARIO_ALUNO = BigInteger.ONE;

    public static void main(String[] args) throws Exception {
        FinanceiroService servico = new FinanceiroService_Service().getFinanceiroService();
        LocalDate hoje = LocalDate.now();

        System.out.println("=== StrategiFood: cliente Java -> serviço SOAP em Python ===");

        titulo("1. emitirRecibo (válido)");
        if (args.length > 0) {
            chamar(() -> mostrar(servico.emitirRecibo(new BigInteger(args[0]))));
        } else {
            System.out.println("   (pulado: informe uma venda CONFIRMADO, ex.: -Dexec.args=\"5\")");
        }

        titulo("2. consultarExtrato (válido): usuário 1, mês atual");
        chamar(() -> mostrar(servico.consultarExtrato(USUARIO_ALUNO, data(hoje.withDayOfMonth(1)), data(hoje))));

        titulo("3. emitirRecibo (inválido): venda inexistente");
        chamar(() -> mostrar(servico.emitirRecibo(BigInteger.valueOf(999_999))));

        titulo("4. consultarExtrato (inválido): dataInicio depois de dataFim");
        chamar(() -> mostrar(servico.consultarExtrato(USUARIO_ALUNO, data(hoje), data(hoje.minusMonths(1)))));
    }

    /** Executa uma chamada e, se o servidor devolver um SOAP Fault, mostra o código e a mensagem. */
    private static void chamar(Runnable chamada) {
        try {
            chamada.run();
        } catch (SOAPFaultException e) {
            System.out.println("   SOAP Fault recebido");
            System.out.println("   faultcode:   " + e.getFault().getFaultCodeAsQName().getLocalPart());
            System.out.println("   faultstring: " + e.getFault().getFaultString());
        }
    }

    private static void mostrar(Recibo r) {
        System.out.printf("   Recibo %s da venda %s (pedido %s), emitido em %s%n",
                r.getNumero(), r.getVendaId(), r.getPedidoId(), r.getEmitidoEm());
        System.out.printf("   subtotal R$ %s + taxa de serviço R$ %s = total R$ %s%n",
                r.getSubtotal(), r.getTaxaServico(), r.getTotal());
    }

    private static void mostrar(Extrato e) {
        System.out.printf("   Usuário %s, de %s a %s%n", e.getUsuarioId(), e.getDataInicio(), e.getDataFim());
        System.out.printf("   %s compra(s), total gasto R$ %s | %s venda(s), total recebido R$ %s%n",
                e.getQuantidadeCompras(), e.getTotalGasto(), e.getQuantidadeVendas(), e.getTotalRecebido());
        for (Lancamento l : e.getLancamentos().getLancamento()) {
            System.out.printf("     - %-6s %s  venda %s  total R$ %s%n", l.getTipo(), l.getNumero(), l.getVendaId(), l.getTotal());
        }
    }

    private static XMLGregorianCalendar data(LocalDate d) {
        try {
            return DatatypeFactory.newInstance().newXMLGregorianCalendar(d.toString());
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    private static void titulo(String texto) {
        System.out.println("\n> " + texto);
    }
}
