import re

def convert():
    with open('docs/IEEE_Conference_Paper_2025.md', 'r', encoding='utf-8') as f:
        md = f.read()

    tex = r"""\documentclass[conference]{IEEEtran}
\usepackage{cite}
\usepackage{amsmath,amssymb,amsfonts}
\usepackage{algorithmic}
\usepackage{graphicx}
\usepackage{textcomp}
\usepackage{xcolor}
\def\BibTeX{{\rm B\kern-.05em{\sc i\kern-.025em b}\kern-.08em
    T\kern-.1667em\lower.7ex\hbox{E}\kern-.125emX}}
\begin{document}

\title{Trustara AI: A Unified Framework for Trustworthy Machine Learning with Temporal Explainability, Fairness Engineering, and Continuous Trust Scoring}

\author{\IEEEauthorblockN{Mugesh Kumar M.}
\IEEEauthorblockA{\textit{Department of Computer Science and Engineering} \\
\textit{Trust-AI Institute}\\
Chennai, India \\
mugesh.kumar@trustai.edu}
}

\maketitle
"""
    
    body = md.split('## Abstract')[1]
    
    abstract_text, rest = body.split('**Index Terms**', 1)
    tex += "\\begin{abstract}\n" + abstract_text.strip() + "\n\\end{abstract}\n\n"
    
    index_terms, rest = rest.split('---', 1)
    index_terms = index_terms.replace('—', '').strip()
    tex += "\\begin{IEEEkeywords}\n" + index_terms + "\n\\end{IEEEkeywords}\n\n"
    
    sections = rest.split('## ')
    for sec in sections:
        if not sec.strip(): continue
        lines = sec.strip().split('\n')
        title = lines[0].strip()
        
        if title.startswith('I. ') or title.startswith('II. ') or title.startswith('III. ') or title.startswith('IV. ') or title.startswith('V. ') or title.startswith('VI. ') or title == 'References':
            sec_name = title.split('. ', 1)[-1] if '. ' in title else title
            if sec_name == 'References':
                continue
            tex += f"\\section{{{sec_name}}}\n"
        else:
            continue
            
        content = '\n'.join(lines[1:]).strip()
        
        content = re.sub(r'### ([A-Z]\. [^\n]+)', r'\\subsection{\1}', content)
        
        content = re.sub(r'!\[.*?\]\(\.\./(notebooks/figures_backend/.*?)\)', 
                         r'\\begin{figure}[htbp]\n\\centerline{\\includegraphics[width=\\columnwidth]{\1}}\n\\caption{Figure}\n\\label{fig}\n\\end{figure}', 
                         content)
                         
        content = re.sub(r'\*\*(.*?)\*\*', r'\\textbf{\1}', content)
        content = re.sub(r'\*(.*?)\*', r'\\textit{\1}', content)
        
        tex += content + "\n\n"
    
    tex += r"""
\begin{thebibliography}{00}
\bibitem{b1} Kaggle, ``State of Data Science and Machine Learning 2022,'' \textit{Kaggle Industry Survey}, 2022.
\bibitem{b2} Gartner, ``Top Strategic Technology Trends for 2023,'' \textit{Gartner Research Report}, 2022.
\bibitem{b3} A. Paleyes, R.-G. Urma, and N. D. Lawrence, ``Challenges in Deploying Machine Learning: A Survey of Case Studies,'' \textit{ACM Computing Surveys}, vol. 55, no. 6, pp. 1--29, 2022.
\bibitem{b4} European Parliament, ``General Data Protection Regulation (GDPR), Article 22: Automated Individual Decision-Making, Including Profiling,'' \textit{Official Journal of the EU}, L 119, pp. 1--88, May 2016.
\bibitem{b5} European Commission, ``Proposal for a Regulation on Artificial Intelligence (EU AI Act),'' \textit{COM/2021/206 final}, 2021.
\bibitem{b6} Consumer Financial Protection Bureau, ``Fair Credit Reporting Act,'' \textit{15 U.S.C. \S 1681}, 2018.
\bibitem{b7} A. Campbell et al., ``Great Expectations: Data Quality for Machine Learning Pipelines,'' \textit{Proc. 3rd Workshop on Data Management for End-to-End ML (DEEM)}, pp. 1--4, 2019.
\bibitem{b8} S. Schelter et al., ``Automating Large-Scale Data Quality Verification,'' \textit{Proc. VLDB Endowment}, vol. 11, no. 12, pp. 1781--1794, 2018.
\bibitem{b9} S. M. Lundberg and S.-I. Lee, ``A Unified Approach to Interpreting Model Predictions,'' \textit{Advances in Neural Information Processing Systems (NeurIPS)}, vol. 30, pp. 4765--4774, 2017.
\bibitem{b10} M. T. Ribeiro, S. Singh, and C. Guestrin, ```Why Should I Trust You?': Explaining the Predictions of Any Classifier,'' \textit{Proc. 22nd ACM SIGKDD}, pp. 1135--1144, 2016.
\bibitem{b11} M. Zaharia et al., ``Accelerating the Machine Learning Lifecycle with MLflow,'' \textit{IEEE Data Engineering Bulletin}, vol. 41, no. 4, pp. 39--45, 2018.
\bibitem{b12} R. K. E. Bellamy et al., ``AI Fairness 360: An Extensible Toolkit for Detecting and Mitigating Algorithmic Bias,'' \textit{IBM Journal of Research and Development}, vol. 63, no. 4/5, pp. 4:1--4:15, 2019.
\bibitem{b13} M. Weerts et al., ``Fairlearn: Assessing and Improving Fairness of AI Systems,'' \textit{Journal of Machine Learning Research}, vol. 24, no. 257, pp. 1--8, 2023.
\bibitem{b14} S. Brugman, ``pandas-profiling: Exploratory Data Analysis for Python,'' GitHub Repository, 2019.
\bibitem{b15} M. T. Ribeiro, S. Singh, and C. Guestrin, ``Anchors: High-Precision Model-Agnostic Explanations,'' \textit{Proc. AAAI Conf. on Artificial Intelligence}, vol. 32, no. 1, 2018.
\bibitem{b16} M. Sundararajan, A. Taly, and Q. Yan, ``Axiomatic Attribution for Deep Networks,'' \textit{Proc. ICML}, pp. 3319--3328, 2017.
\bibitem{b17} F. Kamiran and T. Calders, ``Data Preprocessing Techniques for Classification without Discrimination,'' \textit{Knowledge and Information Systems}, vol. 33, no. 1, pp. 1--33, 2012.
\bibitem{b18} B. Goodman and S. Flaxman, ``European Union Regulations on Algorithmic Decision-Making and a 'Right to Explanation','' \textit{AI Magazine}, vol. 38, no. 3, pp. 50--57, 2017.
\bibitem{b19} D. Sculley et al., ``Hidden Technical Debt in Machine Learning Systems,'' \textit{NeurIPS}, vol. 28, 2015.
\bibitem{b20} National Institute of Standards and Technology, ``AI Risk Management Framework (AI RMF 1.0),'' \textit{NIST AI 100-1}, U.S. Department of Commerce, 2023.
\bibitem{b21} E. Fumagalli et al., ``Feature Importance Streams for Explaining Model Changes,'' \textit{Machine Learning}, 2023.
\bibitem{b22} M. Muschalik et al., ``Agnostic Explanation of Model Change based on Feature Importance,'' \textit{arXiv preprint arXiv:2207.12220}, 2022.
\bibitem{b23} J. Stodt et al., ``Explainable Concept Drift Detection: A SHAP-Centric Approach for Identifying Evolving Distributions,'' \textit{Proc. Future of Information and Communication Conference (FTC)}, 2025.
\bibitem{b24} J. Dem\v{s}ar and Z. Bosni\'{c}, ``Detecting concept drift in data streams using model explanation,'' \textit{Expert Systems with Applications}, vol. 92, pp. 546--559, 2018.
\bibitem{b25} J. Brookhouse and A. A. Freitas, ``Fair Feature Selection: A Comparison of Multi-Objective Genetic Algorithms,'' \textit{arXiv preprint arXiv:2310.02752}, 2023.
\bibitem{b26} A. Njoku et al., ``A data-science pipeline to enable the Interpretability of Many-Objective Feature Selection,'' \textit{arXiv preprint arXiv:2311.18746}, 2023.
\end{thebibliography}

\end{document}
"""
    
    with open('docs/Trustara_AI_IEEE_Paper.tex', 'w', encoding='utf-8') as f:
        f.write(tex)
    
    print("LaTeX file generated successfully.")

if __name__ == '__main__':
    convert()
