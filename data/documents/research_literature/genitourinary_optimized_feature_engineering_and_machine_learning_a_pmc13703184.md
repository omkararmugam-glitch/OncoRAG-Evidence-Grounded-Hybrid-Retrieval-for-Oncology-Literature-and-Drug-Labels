# Optimized Feature Engineering and Machine Learning Approaches for Early Prediction of Renal Cell Carcinoma

> Source: https://europepmc.org/article/PMC/PMC13703184
> Open-access research article, full text from Europe PMC / PMC OA.
> License: cc by
> Journal: Cancers; published 2026
> DOI: 10.3390/cancers18203384
> Curated excerpt: abstract, introduction, results, discussion and conclusions only. Methods, references, figures, tables, acknowledgements, author lists and funding statements removed.
> Research findings, not clinical guidance. Not medical advice.

## Abstract

Keywords: renal cell carcinoma, machine learning, SHAP, clinical features

## Introduction

Renal cancer, renal cell carcinoma (RCC), accounts for 2% to 3% of global cancer diagnoses and mortality. It contributes to 80–85% of all renal cancers. Chronic cancers impact global health statistics and challenge healthcare systems. Long-term diseases such as cardiovascular disease, heart health, diabetes, kidney disease, and high blood pressure impact the health of a person and eventually result in chronic diseases. Aging and poor dietary habits have resulted in chronic renal cancer. Long-term smoking habits impact not only the lungs but also vital organs. Similarly, tobacco gradually affects the vital organs of the body. Therefore, the early detection of chronic diseases will play a pivotal role in the survival of patients, and timely medication and surgery are suggested as per disease progression. Chronic renal cancer is asymptomatic, and patients fail to identify the symptoms until it worsens. The severe symptoms experienced by patients in the final stages of cancer were high fever, blood in urine, and fatigue due to dehydration. A delay in identifying symptoms may lead to eventual death or a lower survival rate. Therefore, there is an urgent need for a model that can predict renal cancer in the early stages.

This research paper aims to identify multiple datasets which have clinical data and apply a hybrid machine learning algorithm for renal cell carcinoma. The literature study identifies various machine learning algorithms used in prediction of renal cell carcinoma. The study suggests a hybrid feature extraction and selection model that can be used for the prediction of renal cell carcinoma using feature engineering applied on various machine learning algorithms.

The research paper comprises clinical input data for model validation. Data preprocessing techniques use various methodologies to clean the data for further processing. Feature engineering methods were used to refine the extracted features for prediction. Machine learning classifiers were used for the final prediction of the model. This study proposes a model for renal cancer prediction using the following steps:

The remainder of this paper is organized as follows: The second section presents a literature review of the methodologies used. The third section describes the dataset. The fourth section includes a detailed description of the methodologies used in the research. The fifth section presents the experimental setup, including the architecture of the research and the methodologies used in the research. The sixth section presents the results and discussion, summarizing the results obtained and discussing the methodology and results. The seventh section concludes with the overall work and future scope of the study. The eighth section is a list of references.

## Literature Survey

Feature engineering incorporates the refinement of features using feature selection and processing of the dataset for filtration and generation of data. Machine learning methodologies in the healthcare domain have been proven to deliver the highest predictable results in a cost-effective manner. The use of Explainable AI (XAI) for the prediction of renal cancer proved beneficial for the explanation of the use of predictive models and feature importance. The use of AI in healthcare helps enhance the prediction results and, eventually, the overall model performance. R. Sawhney et al.  represents a comparative study of machine learning algorithms, including the MLP classifier, which predicts the result with 99% accuracy. The model predicts 25 clinical features, and an Artificial Neural Network (ANN) proves to be the best fit with 100% accuracy. Feature selection techniques, such as Principal Component Analysis (PCA) and correlation analysis, are used. Md J. Raihan et al.  proposed an XGBoost classifier for chronic renal cancer prediction. The predicted model provides an accuracy of 99.16%, and with the use of the Biogeography-Based Optimization (BBO) algorithm, the accuracy increases to 98.33%. The impactful features used were represented using the SHAP analysis.

I. Ibrahim et al.  presents a multiprocessing interface of genetic algorithms for optimizing disease prediction. The MLP was processed by the multiprocessing genetic algorithm (MIGA) to achieve an accuracy of 100% for chronic renal cancer. The modified perturbed MLP model proposed by Wang et al.  outperformed traditional deep learning and Random Forest algorithms. The PMLP predicted the best accuracy of AUC 0.998 for bone, brain, liver, and lung metastases. For a comparative analysis of clinical data and images, Jie Xu et al.  compared the execution of machine learning algorithms with the highest accuracy of MLP with an AUC of 0.705 using clinical data. M.L. Jacquline et al.  used the hybrid model Enhanced Butterfly Optimization and Improved Artificial Neural Network (EBO-IANN) algorithm for the prediction of chronic renal cancer, and it gave the accuracy in the range of 95.9–98.9%.

Jamim et al.  compared multiple chronic diseases using two datasets from Abu Dhabi Hospital and India and showed prediction results of 96% and 100%, respectively, for chronic renal cancer. Sumon et al.  compared the MLP classifier with all machine learning classifiers for the classification of heart disease and used SHAP to highlight the features that contributed to improving the performance of the model. Wen H. et al.  explains the evaluation metrics and use of SHAP for key performance indicators.

shows a review of the papers used to analyze the dataset for prediction, along with the feature selection and extraction methods used for refining the data and the classification method used for the prediction of the filtered dataset and its performance evaluation at the end. The Inferences section will infer the findings or gaps identified through the study. As per the gaps identified in the below table, the feature engineering technique is applied on all the datasets and results will be compared.

## Dataset

The dataset used to generate the clinical data prediction model was obtained from various publicly available data sources. The Cancer Genome Atlas (TCGA)  dataset is available for cancer researchers worldwide. The Tawam Hospital in Al-Ain City (Abu Dhabi)  provides data from hospitals for cancer research, whereas the UCI India  dataset also has data available with patient details. The chronic kidney disease (CKD) dataset provides detailed clinical information regarding the kidney area rather than focusing on the complete renal area. The RCC on the other hand focuses on the renal area which contains the kidney, urinary bladder, ureters, urethra, renal pelvis, etc. The CKD condition is a main cause of RCC which identifies the kidney damage condition. Considering RCC in a broader perspective helps in identifying the severity of the kidney disease in prediction. The following dataset focuses mainly on the renal area which includes parameters like ‘eGFR’ which evaluate the Estimated Glomerular Filtration Rate. The following dataset was selected, which was available online.

**3.1. The Cancer Genome Atlas (TCGA).** The TCGA Program offers researchers access to all cancer datasets to facilitate cancer research. The dataset has 60 features and 210 patient data, of which 37 features were finalized and 23 features were dropped as per the feature engineering. The accepted features included sex, disease history such as cardiovascular disease, renal cancer, smoking history, and vital status.

**3.2. Tawam Hospital in Al-Ain City (Abu Dhabi).** The Tawam Hospital dataset provides access to clinical data for researchers in renal cancer prediction. The medical records of 491 patients from January 2008 to December 2008, including 241 women and 250 men, were reviewed. The dataset has 22 features of 491 patients, of which 21 features are considered, and one feature is dropped after feature engineering. The accepted features include sex, disease history such as diabetes, cardiovascular disease, obesity, and eGFR.

**3.3. India.** The UCI India dataset was collected from a hospital for chronic renal cancer prediction as CKD and NotCKD. The dataset consisted of 400 medical records collected over two months. The dataset has 26 features of 400 patients, of which 23 features were selected, and 3 features were dropped after feature engineering. The accepted features include age, sex, hemoglobin level, high-risk factors, and cancer status. The below shows a comparison of the dataset with the distribution of dataset information.

## Results

In the proposed research, the predictive model predicts renal cancer using clinical data from three different datasets. Each dataset was examined using machine learning classifiers, and the results were compared. The use of multiple datasets for renal cancer helps validate the prediction model. The proposed approach encompasses precise prediction, which helps enhance the cost-effectiveness and prediction results.

**5.1. Results of the TCGA Dataset.** The Cancer Genome Atlas (TCGA)  program offers a dataset for renal cancer prediction clinical data for research. The output after feature engineering on the TCGA dataset with the various machine learning classifiers is represented in the below.

The comparison in the above shows the best performance of the multilevel perceptron model, with an accuracy of 98%, precision of 0.97%, recall of 100%, specificity of 75.5%, F1 score of 98%, and MCC of 0.85. The MLP employs feature engineering with clinical data to maximize its ability to predict renal cancer. The comparative analysis of the TCGA dataset-based model performance can be represented graphically in below.

The SHapley Additive exPlanation (SHAP)  method was applied on the TCGA dataset to determine the significance of features in predicting renal cancer. shows the feature distribution and its importance in renal cancer prediction.

Features such as the tumor histologic subtype for renal cell carcinoma and oncocytoma prominently impact the prediction of renal cancer. However, the pathology T stage 1a value and number of visits, along with the male sex, affected the overall results. In addition, features such as pathology T stage 3 and 1b less affect the prediction results. The SHAP values show features that have an impact on the prediction results.

**5.2. Results of the Tawam Hospital in Al-Ain City (Abu Dhabi) Dataset.** The Abu Dhabi dataset offers renal cancer patient information; the results after processing are shown in.

The comparison in the above table shows the best performance of the Multilevel Perceptron with 96% accuracy, precision 88%, recall 72%, specificity 98%, F1 score 80% and MCC 0.78, which is acceptable and shows the best performance compared to the other machine learning classifiers and is similar to the XGBoost model. MLP and XGBoost produced identical outcomes when applied to the feature-engineered clinical data used to predict renal cancer. The comparative analysis of the Tawam Hospital in Al-Ain City (Abu Dhabi) dataset-based model performance can be represented graphically in as below.

The SHAP method was applied to the Tawam Hospital in Al-Ain City (Abu Dhabi) dataset to determine significant features in predicting renal cancer. shows the feature distribution and its importance in renal cancer prediction.

SHAP shows important features that contribute to the prediction result of the hospital data, such as TimeToEventMonths, dbBaseline, and eGFRBaseline values. HistorySmoking, Sex, DLDmeds, and HTNmeds likely impacted the final prediction results.

**5.3. Results of the India Dataset.** The comparison in shows the best performance of the MLP with predominant accuracy, precision, recall, specificity, and F1 score with an MCC of 1.00; MLP, Logistic Regression, Random Forest, Gradient Boost, and XGBoost yielded comparable outcomes for the Indian clinical dataset while performing renal cancer predictions.

The performance of the India dataset exhibits a uniform performance because of few dataset constraints like the dataset size is small, the dataset is highly predictable due to deterministic combination of features, the data lacks noise, etc. The comparative analysis of the India dataset-based model performance can be represented graphically in as below.

The SHAP method was applied to the Indian dataset to determine the significance of features in predicting renal cancer. shows the feature distribution and its importance in renal cancer prediction.

The SHAP figure above shows the impact of the rbc_normal and high_creatinine_risk values along with specific gravity, that is, sg, for the prediction of cancer. The feature values, such as papillary renal cell carcinoma that is pcc_present along with superoxide dismutase that is sod along with peritumoral pseudocapsule that is pc_normal, are less impactful for prediction.

The overall comparison of all the datasets can be represented as below in. along with the literature survey.

## Conclusions

Identifying renal cancer at an early stage within the healthcare sector opens up opportunities for researchers to apply AI to analyze medical data and enhance prediction outcomes. The results of this proposed research aim to forecast chronic renal cancer. The effectiveness of the outcomes was validated by evaluating the results across three distinct datasets using machine learning techniques. The integration of a Multilevel Perceptron and feature-engineered dataset proves an effective solution for all the renal cancer clinical datasets. The proposed model shows efficient results for the accurate prediction of individuals and subsequently paves the way for healthcare enhancement and disease prediction.

The model incorporates feature engineering methodologies, such as feature classification and feature selection, to select the appropriate set of features for the prediction of renal cancer. Feature engineering methodologies were used to encode the categorical data, generate binary risk flags, and create interactive features, which eventually helped boost the results to efficiently predict renal cancer. Correlation pruning eliminates the most correlated features from one or more feature sets, whereas outlier handling identifies and handles outliers.

The model demonstrated remarkable performance using feature engineering and machine learning classifiers. The evaluation consisted of a comparative analysis of three datasets for renal cancer prediction. The proposed model performs the best for the Multilevel Perceptron, which uses a feed-forward model for the prediction of renal cancer. Through the comparison of all three datasets, the results not only show the impressive performance of the MLP but also its effectiveness in the field of healthcare. Employing XAI aids in illustrating the significant features derived from the dataset for predicting renal cancer. It not only provides a visual representation of these features but also enhances our understanding of their importance in renal cancer prediction.

The chronic renal cancer model is cost-effective and efficient for prediction. The model can be checked for other chronic cancers. The use of multimodality along with clinical data boosts the prediction results and metastasis. The research areas can be explored not only in the healthcare domain but also in the research of other chronic cancers. The study is limited to a clinical dataset, whereas we can add multimodality to enhance the prediction results. Another limitation is on the use of a public dataset which has missing information, as the dataset is built from the demographics and lifestyle of people. Future work could consider using a dataset with the same demographics and comparing the results to improve the relatability of the proposed model.
