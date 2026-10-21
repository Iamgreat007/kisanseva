import React, { useState, useEffect, useRef } from 'react';

/* ============================================================
   KisanSeva (FasalSetu) — v2.0
   Data-driven Farmer ID authentication + GSS stock allocation
   ============================================================ */

// ---------- 1. EMBEDDED EXCEL DATABASES ----------

const MOCK_EXCEL_FARMERS = [
  { sno: 1, farmerId: '99999999800', name: 'Aarav Singh', gender: 'Male', land: 18, gss: 'Harsoli', branch: 'Dudu' },
  { sno: 2, farmerId: '99999999801', name: 'Priya Singh', gender: 'Female', land: 17, gss: 'Aasalpur', branch: 'Bagru' },
  { sno: 3, farmerId: '99999999802', name: 'Vivaan Gupta', gender: 'Male', land: 47, gss: 'Bagru', branch: 'Bagru' },
  { sno: 4, farmerId: '99999999803', name: 'Ananya Sharma', gender: 'Female', land: 47, gss: 'Begas', branch: 'Bagru' },
  { sno: 5, farmerId: '99999999804', name: 'Aditya Gupta', gender: 'Male', land: 29, gss: 'Bobas', branch: 'Bagru' },
  { sno: 6, farmerId: '99999999805', name: 'Diya Choudhary', gender: 'Female', land: 34, gss: 'Boraj', branch: 'Bagru' },
  { sno: 7, farmerId: '99999999806', name: 'Arjun Mishra', gender: 'Male', land: 33, gss: 'Ajayrajpura', branch: 'Bagru' },
  { sno: 8, farmerId: '99999999807', name: 'Isha Nair', gender: 'Female', land: 39, gss: 'Dhhmikala', branch: 'Bagru' },
  { sno: 9, farmerId: '99999999808', name: 'Sai Singh', gender: 'Male', land: 18, gss: 'Gadota', branch: 'Bagru' },
  { sno: 10, farmerId: '99999999809', name: 'Avani Singh', gender: 'Female', land: 11, gss: 'Jhag', branch: 'Bagru' },
  { sno: 11, farmerId: '99999999810', name: 'Reyansh Yadav', gender: 'Male', land: 5, gss: 'Kalwara', branch: 'Bagru' },
  { sno: 12, farmerId: '99999999811', name: 'Riya Mishra', gender: 'Female', land: 45, gss: 'Khedi Aidan Ka Bas', branch: 'Bagru' },
  { sno: 13, farmerId: '99999999812', name: 'Aayan Nair', gender: 'Male', land: 39, gss: 'Mahapura', branch: 'Bagru' },
  { sno: 14, farmerId: '99999999813', name: 'Shreya Jha', gender: 'Female', land: 22, gss: 'Mahhla', branch: 'Bagru' },
  { sno: 15, farmerId: '99999999814', name: 'Krishna Yadav', gender: 'Male', land: 12, gss: 'Rampurauti', branch: 'Bagru' },
  { sno: 16, farmerId: '99999999815', name: 'Neera Choudhary', gender: 'Female', land: 5, gss: 'Swaijaisinghpura', branch: 'Bagru' },
  { sno: 17, farmerId: '99999999816', name: 'Ishaan Joshi', gender: 'Male', land: 50, gss: 'Ugariyawas', branch: 'Bagru' },
  { sno: 18, farmerId: '99999999817', name: 'Kavita Singh', gender: 'Female', land: 19, gss: 'Bhankrota', branch: 'Bagru' },
  { sno: 19, farmerId: '99999999818', name: 'Shaurya Nair', gender: 'Male', land: 47, gss: 'Dhaniboraj', branch: 'Bagru' },
  { sno: 20, farmerId: '99999999819', name: 'Anjali Reddy', gender: 'Female', land: 46, gss: 'Deoliya', branch: 'Bagru' },
  { sno: 21, farmerId: '99999999820', name: 'Aryan Kumar', gender: 'Male', land: 9, gss: 'Bhambhoriya', branch: 'Bagru' },
  { sno: 22, farmerId: '99999999821', name: 'Sita Singh', gender: 'Female', land: 47, gss: 'Awaniya', branch: 'Bagru' },
  { sno: 23, farmerId: '99999999822', name: 'Ayushman Mishra', gender: 'Male', land: 5, gss: 'Badwa', branch: 'Bassi' },
  { sno: 24, farmerId: '99999999823', name: 'Gita Jha', gender: 'Female', land: 40, gss: 'Bainada', branch: 'Bassi' },
  { sno: 25, farmerId: '99999999824', name: 'Rohit Patel', gender: 'Male', land: 16, gss: 'Banskho', branch: 'Bassi' },
  { sno: 26, farmerId: '99999999825', name: 'Radha Sharma', gender: 'Female', land: 21, gss: 'Chwandiya', branch: 'Bassi' },
  { sno: 27, farmerId: '99999999826', name: 'Rahul Kumar', gender: 'Male', land: 35, gss: 'Dudhli', branch: 'Bassi' },
  { sno: 28, farmerId: '99999999827', name: 'Meena Das', gender: 'Female', land: 41, gss: 'Hans Mahal', branch: 'Bassi' },
  { sno: 29, farmerId: '99999999828', name: 'Vijay Patel', gender: 'Male', land: 15, gss: 'Jatwara', branch: 'Bassi' },
  { sno: 30, farmerId: '99999999829', name: 'Sunita Reddy', gender: 'Female', land: 43, gss: 'Jeetawala', branch: 'Bassi' },
  { sno: 31, farmerId: '99999999830', name: 'Amit Patel', gender: 'Male', land: 49, gss: 'Kacholiya', branch: 'Bassi' },
  { sno: 32, farmerId: '99999999831', name: 'Anita Gupta', gender: 'Female', land: 48, gss: 'Kanota', branch: 'Bassi' },
  { sno: 33, farmerId: '99999999832', name: 'Sanjay Yadav', gender: 'Male', land: 38, gss: 'Mohanpura', branch: 'Bassi' },
  { sno: 34, farmerId: '99999999833', name: 'Pinky Mishra', gender: 'Female', land: 24, gss: 'Palawala', branch: 'Bassi' },
  { sno: 35, farmerId: '99999999834', name: 'Vikram Gupta', gender: 'Male', land: 23, gss: 'Patan', branch: 'Bassi' },
  { sno: 36, farmerId: '99999999835', name: 'Pooja Das', gender: 'Female', land: 31, gss: 'Ramsar Palawala', branch: 'Bassi' },
  { sno: 37, farmerId: '99999999836', name: 'Deepak Verma', gender: 'Male', land: 2, gss: 'Sambhriya', branch: 'Bassi' },
  { sno: 38, farmerId: '99999999837', name: 'Jyoti Nair', gender: 'Female', land: 46, gss: 'Toda Bhata', branch: 'Bassi' },
  { sno: 39, farmerId: '99999999838', name: 'Anil Sharma', gender: 'Male', land: 9, gss: 'Bassi', branch: 'Bassi' },
  { sno: 40, farmerId: '99999999839', name: 'Aarti Singh', gender: 'Female', land: 32, gss: 'Khijuriya', branch: 'Bassi' },
  { sno: 41, farmerId: '99999999840', name: 'Sunil Das', gender: 'Male', land: 14, gss: 'Mansar Kheri', branch: 'Bassi' },
  { sno: 42, farmerId: '99999999841', name: 'Kiran Choudhary', gender: 'Female', land: 35, gss: 'Sindoli', branch: 'Bassi' },
  { sno: 43, farmerId: '99999999842', name: 'Rajesh Das', gender: 'Male', land: 9, gss: 'Badapadampura', branch: 'Chaksu' },
  { sno: 44, farmerId: '99999999843', name: 'Lata Kumar', gender: 'Female', land: 48, gss: 'Anandpura', branch: 'Chaksu' },
  { sno: 45, farmerId: '99999999844', name: 'Ramesh Reddy', gender: 'Male', land: 40, gss: 'Badodiya', branch: 'Chaksu' },
  { sno: 46, farmerId: '99999999845', name: 'Suman Mishra', gender: 'Female', land: 15, gss: 'Chandlai', branch: 'Chaksu' },
  { sno: 47, farmerId: '99999999846', name: 'Suresh Joshi', gender: 'Male', land: 4, gss: 'Haripura', branch: 'Chaksu' },
  { sno: 48, farmerId: '99999999847', name: 'Rekha Sharma', gender: 'Female', land: 26, gss: 'Kadeda', branch: 'Chaksu' },
  { sno: 49, farmerId: '99999999848', name: 'Mahesh Reddy', gender: 'Male', land: 48, gss: 'karedakhurd', branch: 'Chaksu' },
  { sno: 50, farmerId: '99999999849', name: 'Babita Choudhary', gender: 'Female', land: 8, gss: 'Kuthon', branch: 'Chaksu' },
  { sno: 51, farmerId: '99999999850', name: 'Dinesh Verma', gender: 'Male', land: 27, gss: 'Nimodiya', branch: 'Chaksu' },
  { sno: 52, farmerId: '99999999851', name: 'Chanda Reddy', gender: 'Female', land: 45, gss: 'Bajdoli', branch: 'Chaksu' },
  { sno: 53, farmerId: '99999999852', name: 'Manoj Jha', gender: 'Male', land: 47, gss: 'Swaimadhoshingpura', branch: 'Chaksu' },
  { sno: 54, farmerId: '99999999853', name: 'Maya Yadav', gender: 'Female', land: 11, gss: 'Tamadiya', branch: 'Chaksu' },
  { sno: 55, farmerId: '99999999854', name: 'Harish Mishra', gender: 'Male', land: 41, gss: 'Thali-Chaksu', branch: 'Chaksu' },
  { sno: 56, farmerId: '99999999855', name: 'Nisha Choudhary', gender: 'Female', land: 44, gss: 'Titriya', branch: 'Chaksu' },
  { sno: 57, farmerId: '99999999856', name: 'Alok Reddy', gender: 'Male', land: 43, gss: 'Tomlikabas', branch: 'Chaksu' },
  { sno: 58, farmerId: '99999999857', name: 'Preeti Mishra', gender: 'Female', land: 32, gss: 'Chaksu', branch: 'Chaksu' },
  { sno: 59, farmerId: '99999999858', name: 'Pankaj Singh', gender: 'Male', land: 36, gss: 'Chandel', branch: 'Chaksu' },
  { sno: 60, farmerId: '99999999859', name: 'Ritu Kumar', gender: 'Female', land: 4, gss: 'Mandaliya', branch: 'Chaksu' },
  { sno: 61, farmerId: '99999999860', name: 'Ravi Singh', gender: 'Male', land: 46, gss: 'Shivdaspura', branch: 'Chaksu' },
  { sno: 62, farmerId: '99999999861', name: 'Swati Yadav', gender: 'Female', land: 30, gss: 'Shkkarkhawda', branch: 'Chaksu' },
  { sno: 63, farmerId: '99999999862', name: 'Sandeep Reddy', gender: 'Male', land: 12, gss: 'Tutoli', branch: 'Chaksu' },
  { sno: 64, farmerId: '99999999863', name: 'Soni Verma', gender: 'Female', land: 5, gss: 'Yarlipura', branch: 'Chaksu' },
  { sno: 65, farmerId: '99999999864', name: 'Abhishek Joshi', gender: 'Male', land: 32, gss: 'Dola ka bas', branch: 'Chomu' },
  { sno: 66, farmerId: '99999999865', name: 'Monika Yadav', gender: 'Female', land: 50, gss: 'Bagdo ka bas', branch: 'Chomu' },
  { sno: 67, farmerId: '99999999866', name: 'Akash Joshi', gender: 'Male', land: 5, gss: 'Dhawli', branch: 'Chomu' },
  { sno: 68, farmerId: '99999999867', name: 'Deepika Choudhary', gender: 'Female', land: 14, gss: 'Jaisinghpura-Guwardi', branch: 'Chomu' },
  { sno: 69, farmerId: '99999999868', name: 'Gaurav Das', gender: 'Male', land: 17, gss: 'Jaitpura', branch: 'Chomu' },
  { sno: 70, farmerId: '99999999869', name: 'Priyanka Joshi', gender: 'Female', land: 12, gss: 'Jatawali', branch: 'Chomu' },
  { sno: 71, farmerId: '99999999870', name: 'Anuj Nair', gender: 'Male', land: 8, gss: 'Manda-Bhinda', branch: 'Chomu' },
  { sno: 72, farmerId: '99999999871', name: 'Komal Kumar', gender: 'Female', land: 4, gss: 'Morija', branch: 'Chomu' },
  { sno: 73, farmerId: '99999999872', name: 'Vikas Jha', gender: 'Male', land: 10, gss: 'Phatehpura Bansa', branch: 'Chomu' },
  { sno: 74, farmerId: '99999999873', name: 'Payal Das', gender: 'Female', land: 15, gss: 'Rampura', branch: 'Chomu' },
  { sno: 75, farmerId: '99999999874', name: 'Ashok Reddy', gender: 'Male', land: 43, gss: 'Samod', branch: 'Chomu' },
  { sno: 76, farmerId: '99999999875', name: 'Mamta Joshi', gender: 'Female', land: 7, gss: 'Chithwari', branch: 'Chomu' },
  { sno: 77, farmerId: '99999999876', name: 'Karan Nair', gender: 'Male', land: 9, gss: 'Choup', branch: 'Chomu' },
  { sno: 78, farmerId: '99999999877', name: 'Sapna Kumar', gender: 'Female', land: 18, gss: 'Ghenoi', branch: 'Chomu' },
  { sno: 79, farmerId: '99999999878', name: 'Arun Gupta', gender: 'Male', land: 6, gss: 'Kaladera', branch: 'Chomu' },
  { sno: 80, farmerId: '99999999879', name: 'Seema Jha', gender: 'Female', land: 46, gss: 'Mahar Khurd', branch: 'Chomu' },
  { sno: 81, farmerId: '99999999880', name: 'Pradeep Kumar', gender: 'Male', land: 48, gss: 'Manpuramachedi', branch: 'Chomu' },
  { sno: 82, farmerId: '99999999881', name: 'Rani Joshi', gender: 'Female', land: 27, gss: 'Rundal', branch: 'Chomu' },
  { sno: 83, farmerId: '99999999882', name: 'Satish Verma', gender: 'Male', land: 4, gss: 'Bhatton ki Gali', branch: 'Chomu' },
  { sno: 84, farmerId: '99999999883', name: 'Kajal Gupta', gender: 'Female', land: 36, gss: 'Ghatwada', branch: 'Chomu' },
  { sno: 85, farmerId: '99999999884', name: 'Yogesh Mishra', gender: 'Male', land: 29, gss: 'Bilonchi', branch: 'Chomu' },
  { sno: 86, farmerId: '99999999885', name: 'Sheetal Nair', gender: 'Female', land: 32, gss: 'Bagwada', branch: 'Chomu' },
  { sno: 87, farmerId: '99999999886', name: 'Kuldeep Jha', gender: 'Male', land: 30, gss: 'Anantpura', branch: 'Chomu' },
  { sno: 88, farmerId: '99999999887', name: 'Megha Mishra', gender: 'Female', land: 23, gss: 'Nayabas', branch: 'Chomu' },
  { sno: 89, farmerId: '99999999888', name: 'Jitendra Nair', gender: 'Male', land: 46, gss: 'Tankarda', branch: 'Chomu' },
  { sno: 90, farmerId: '99999999889', name: 'Neha Sharma', gender: 'Female', land: 31, gss: 'Gagardu', branch: 'Dudu' },
  { sno: 91, farmerId: '99999999890', name: 'Raj Singh', gender: 'Male', land: 35, gss: 'SAWRDA', branch: 'Dudu' },
  { sno: 92, farmerId: '99999999891', name: 'Sakshi Jha', gender: 'Female', land: 14, gss: 'Akepura', branch: 'Dudu' },
  { sno: 93, farmerId: '99999999892', name: 'Dev Jha', gender: 'Male', land: 40, gss: 'Beegolao', branch: 'Dudu' },
  { sno: 94, farmerId: '99999999893', name: 'Tanvi Patel', gender: 'Female', land: 39, gss: 'Biharipura', branch: 'Dudu' },
  { sno: 95, farmerId: '99999999894', name: 'Hari Das', gender: 'Male', land: 18, gss: 'Dantri', branch: 'Dudu' },
  { sno: 96, farmerId: '99999999895', name: 'Nidhi Verma', gender: 'Female', land: 28, gss: 'Dudu', branch: 'Dudu' },
  { sno: 97, farmerId: '99999999896', name: 'Om Das', gender: 'Male', land: 11, gss: 'Gahlota', branch: 'Dudu' },
  { sno: 98, farmerId: '99999999897', name: 'Divya Das', gender: 'Female', land: 15, gss: 'Gainji', branch: 'Dudu' },
  { sno: 99, farmerId: '99999999898', name: 'Nitin Patel', gender: 'Male', land: 28, gss: 'Gangatikhurd', branch: 'Dudu' },
  { sno: 100, farmerId: '99999999899', name: 'Poonam Nair', gender: 'Female', land: 6, gss: 'Gidani', branch: 'Dudu' },];

const MOCK_EXCEL_GSS_STOCK = [
  { sno: 2, gss: 'Aasalpur', branch: 'Bagru', stock: 3833 },
  { sno: 3, gss: 'Bagru', branch: 'Bagru', stock: 997 },
  { sno: 4, gss: 'Begas', branch: 'Bagru', stock: 2840 },
  { sno: 5, gss: 'Bobas', branch: 'Bagru', stock: 4869 },
  { sno: 6, gss: 'Boraj', branch: 'Bagru', stock: 687 },
  { sno: 7, gss: 'Ajayrajpura', branch: 'Bagru', stock: 7708 },
  { sno: 8, gss: 'Dhhmikala', branch: 'Bagru', stock: 3239 },
  { sno: 9, gss: 'Gadota', branch: 'Bagru', stock: 765 },
  { sno: 10, gss: 'Jhag', branch: 'Bagru', stock: 7686 },
  { sno: 11, gss: 'Kalwara', branch: 'Bagru', stock: 5056 },
  { sno: 12, gss: 'Khedi Aidan Ka Bas', branch: 'Bagru', stock: 7699 },
  { sno: 13, gss: 'Mahapura', branch: 'Bagru', stock: 8033 },
  { sno: 14, gss: 'Mahhla', branch: 'Bagru', stock: 4298 },
  { sno: 15, gss: 'Rampurauti', branch: 'Bagru', stock: 3659 },
  { sno: 16, gss: 'Swaijaisinghpura', branch: 'Bagru', stock: 2483 },
  { sno: 17, gss: 'Ugariyawas', branch: 'Bagru', stock: 5415 },
  { sno: 18, gss: 'Bhankrota', branch: 'Bagru', stock: 6845 },
  { sno: 19, gss: 'Dhaniboraj', branch: 'Bagru', stock: 6249 },
  { sno: 20, gss: 'Deoliya', branch: 'Bagru', stock: 2153 },
  { sno: 21, gss: 'Bhambhoriya', branch: 'Bagru', stock: 8092 },
  { sno: 22, gss: 'Awaniya', branch: 'Bagru', stock: 7620 },
  { sno: 23, gss: 'Badwa', branch: 'Bassi', stock: 4265 },
  { sno: 24, gss: 'Bainada', branch: 'Bassi', stock: 8479 },
  { sno: 25, gss: 'Banskho', branch: 'Bassi', stock: 5323 },
  { sno: 26, gss: 'Chwandiya', branch: 'Bassi', stock: 2494 },
  { sno: 27, gss: 'Dudhli', branch: 'Bassi', stock: 2792 },
  { sno: 28, gss: 'Hans Mahal', branch: 'Bassi', stock: 2632 },
  { sno: 29, gss: 'Jatwara', branch: 'Bassi', stock: 8397 },
  { sno: 30, gss: 'Jeetawala', branch: 'Bassi', stock: 8555 },
  { sno: 31, gss: 'Kacholiya', branch: 'Bassi', stock: 3130 },
  { sno: 32, gss: 'Kanota', branch: 'Bassi', stock: 3608 },
  { sno: 33, gss: 'Mohanpura', branch: 'Bassi', stock: 6777 },
  { sno: 34, gss: 'Palawala', branch: 'Bassi', stock: 8488 },
  { sno: 35, gss: 'Patan', branch: 'Bassi', stock: 2321 },
  { sno: 36, gss: 'Ramsar Palawala', branch: 'Bassi', stock: 9790 },
  { sno: 37, gss: 'Sambhriya', branch: 'Bassi', stock: 4192 },
  { sno: 38, gss: 'Toda Bhata', branch: 'Bassi', stock: 9464 },
  { sno: 39, gss: 'Bassi', branch: 'Bassi', stock: 5837 },
  { sno: 40, gss: 'Khijuriya', branch: 'Bassi', stock: 2520 },
  { sno: 41, gss: 'Mansar Kheri', branch: 'Bassi', stock: 2886 },
  { sno: 42, gss: 'Sindoli', branch: 'Bassi', stock: 9371 },
  { sno: 43, gss: 'Badapadampura', branch: 'Chaksu', stock: 4391 },
  { sno: 44, gss: 'Anandpura', branch: 'Chaksu', stock: 1251 },
  { sno: 45, gss: 'Badodiya', branch: 'Chaksu', stock: 6342 },
  { sno: 46, gss: 'Chandlai', branch: 'Chaksu', stock: 3273 },
  { sno: 47, gss: 'Haripura', branch: 'Chaksu', stock: 8197 },
  { sno: 48, gss: 'Kadeda', branch: 'Chaksu', stock: 8138 },
  { sno: 49, gss: 'karedakhurd', branch: 'Chaksu', stock: 5247 },
  { sno: 50, gss: 'Kuthon', branch: 'Chaksu', stock: 5117 },
  { sno: 51, gss: 'Nimodiya', branch: 'Chaksu', stock: 4038 },
  { sno: 52, gss: 'Bajdoli', branch: 'Chaksu', stock: 2230 },
  { sno: 53, gss: 'Swaimadhoshingpura', branch: 'Chaksu', stock: 3736 },
  { sno: 54, gss: 'Tamadiya', branch: 'Chaksu', stock: 5695 },
  { sno: 55, gss: 'Thali-Chaksu', branch: 'Chaksu', stock: 4632 },
  { sno: 56, gss: 'Titriya', branch: 'Chaksu', stock: 9594 },
  { sno: 57, gss: 'Tomlikabas', branch: 'Chaksu', stock: 6415 },
  { sno: 58, gss: 'Chaksu', branch: 'Chaksu', stock: 1584 },
  { sno: 59, gss: 'Chandel', branch: 'Chaksu', stock: 4716 },
  { sno: 60, gss: 'Mandaliya', branch: 'Chaksu', stock: 8932 },
  { sno: 61, gss: 'Shivdaspura', branch: 'Chaksu', stock: 6153 },
  { sno: 62, gss: 'Shkkarkhawda', branch: 'Chaksu', stock: 8941 },
  { sno: 63, gss: 'Tutoli', branch: 'Chaksu', stock: 531 },
  { sno: 64, gss: 'Yarlipura', branch: 'Chaksu', stock: 2799 },
  { sno: 65, gss: 'Dola ka bas', branch: 'Chomu', stock: 9167 },
  { sno: 66, gss: 'Bagdo ka bas', branch: 'Chomu', stock: 3839 },
  { sno: 67, gss: 'Dhawli', branch: 'Chomu', stock: 5542 },
  { sno: 68, gss: 'Jaisinghpura-Guwardi', branch: 'Chomu', stock: 1641 },
  { sno: 69, gss: 'Jaitpura', branch: 'Chomu', stock: 821 },
  { sno: 70, gss: 'Jatawali', branch: 'Chomu', stock: 7838 },
  { sno: 71, gss: 'Manda-Bhinda', branch: 'Chomu', stock: 5736 },
  { sno: 72, gss: 'Morija', branch: 'Chomu', stock: 2429 },
  { sno: 73, gss: 'Phatehpura Bansa', branch: 'Chomu', stock: 5572 },
  { sno: 74, gss: 'Rampura', branch: 'Chomu', stock: 6161 },
  { sno: 75, gss: 'Samod', branch: 'Chomu', stock: 723 },
  { sno: 76, gss: 'Chithwari', branch: 'Chomu', stock: 4787 },
  { sno: 77, gss: 'Choup', branch: 'Chomu', stock: 6451 },
  { sno: 78, gss: 'Ghenoi', branch: 'Chomu', stock: 5013 },
  { sno: 79, gss: 'Kaladera', branch: 'Chomu', stock: 2120 },
  { sno: 80, gss: 'Mahar Khurd', branch: 'Chomu', stock: 4493 },
  { sno: 81, gss: 'Manpuramachedi', branch: 'Chomu', stock: 1007 },
  { sno: 82, gss: 'Rundal', branch: 'Chomu', stock: 9057 },
  { sno: 83, gss: 'Bhatton ki Gali', branch: 'Chomu', stock: 9442 },
  { sno: 84, gss: 'Ghatwada', branch: 'Chomu', stock: 7528 },
  { sno: 85, gss: 'Bilonchi', branch: 'Chomu', stock: 3972 },
  { sno: 86, gss: 'Bagwada', branch: 'Chomu', stock: 8352 },
  { sno: 87, gss: 'Anantpura', branch: 'Chomu', stock: 8346 },
  { sno: 88, gss: 'Nayabas', branch: 'Chomu', stock: 4191 },
  { sno: 89, gss: 'Tankarda', branch: 'Chomu', stock: 1259 },
  { sno: 90, gss: 'Gagardu', branch: 'Dudu', stock: 3768 },
  { sno: 91, gss: 'SAWRDA', branch: 'Dudu', stock: 8838 },
  { sno: 92, gss: 'Akepura', branch: 'Dudu', stock: 7852 },
  { sno: 93, gss: 'Beegolao', branch: 'Dudu', stock: 1624 },
  { sno: 94, gss: 'Biharipura', branch: 'Dudu', stock: 5276 },
  { sno: 95, gss: 'Dantri', branch: 'Dudu', stock: 6931 },
  { sno: 96, gss: 'Dudu', branch: 'Dudu', stock: 1150 },
  { sno: 97, gss: 'Gahlota', branch: 'Dudu', stock: 909 },
  { sno: 98, gss: 'Gainji', branch: 'Dudu', stock: 722 },
  { sno: 99, gss: 'Gangatikhurd', branch: 'Dudu', stock: 5423 },
  { sno: 100, gss: 'Gidani', branch: 'Dudu', stock: 1312 },
  { sno: 101, gss: 'Harsoli', branch: 'Dudu', stock: 4667 },
  { sno: 102, gss: 'Kachnariya', branch: 'Dudu', stock: 2853 },
  { sno: 103, gss: 'Khudiyala', branch: 'Dudu', stock: 2747 },
  { sno: 104, gss: 'Lordi', branch: 'Dudu', stock: 7821 },
  { sno: 105, gss: 'Maleda', branch: 'Dudu', stock: 685 },
  { sno: 106, gss: 'Mangalwara', branch: 'Dudu', stock: 7946 },
  { sno: 107, gss: 'Marwa', branch: 'Dudu', stock: 3560 },
  { sno: 108, gss: 'Maujmabad', branch: 'Dudu', stock: 985 },
  { sno: 109, gss: 'Nimli', branch: 'Dudu', stock: 7299 },
  { sno: 110, gss: 'Padasoli', branch: 'Dudu', stock: 4850 },
  { sno: 111, gss: 'Peethawas', branch: 'Dudu', stock: 4163 },
  { sno: 112, gss: 'Rahhlana', branch: 'Dudu', stock: 8030 },
  { sno: 113, gss: 'Saali', branch: 'Dudu', stock: 9881 },
  { sno: 114, gss: 'Sakhun', branch: 'Dudu', stock: 8996 },
  { sno: 115, gss: 'Sawli', branch: 'Dudu', stock: 8998 },
  { sno: 116, gss: 'Seva', branch: 'Dudu', stock: 3960 },
  { sno: 117, gss: 'Sunadiya', branch: 'Dudu', stock: 2691 },
  { sno: 118, gss: 'Reta', branch: 'Dudu', stock: 851 },
  { sno: 119, gss: 'Aalisar', branch: 'Govindgarh', stock: 2104 },
  { sno: 120, gss: 'Aastikala', branch: 'Govindgarh', stock: 7717 },
  { sno: 121, gss: 'Amarpura', branch: 'Govindgarh', stock: 7744 },
  { sno: 122, gss: 'Dhanota', branch: 'Govindgarh', stock: 1359 },
  { sno: 123, gss: 'Dodsar', branch: 'Govindgarh', stock: 2250 },
  { sno: 124, gss: 'Govindgarh', branch: 'Govindgarh', stock: 843 },
  { sno: 125, gss: 'Gudliya', branch: 'Govindgarh', stock: 1903 },
  { sno: 126, gss: 'Hasteda', branch: 'Govindgarh', stock: 3643 },
  { sno: 127, gss: 'Jagatpura', branch: 'Govindgarh', stock: 9098 },
  { sno: 128, gss: 'Khejroli', branch: 'Govindgarh', stock: 2162 },
  { sno: 129, gss: 'Madho ka bas', branch: 'Govindgarh', stock: 7192 },
  { sno: 130, gss: 'Nangalbharda', branch: 'Govindgarh', stock: 8627 },
  { sno: 131, gss: 'Nangalkuju', branch: 'Govindgarh', stock: 1143 },
  { sno: 132, gss: 'Narsinghpura', branch: 'Govindgarh', stock: 2305 },
  { sno: 133, gss: 'Ranjitpura', branch: 'Govindgarh', stock: 4142 },
  { sno: 134, gss: 'Dhoblai', branch: 'Govindgarh', stock: 8698 },
  { sno: 135, gss: 'Singodkhurd', branch: 'Govindgarh', stock: 4487 },
  { sno: 136, gss: 'Tigriya', branch: 'Govindgarh', stock: 3437 },
  { sno: 137, gss: 'Udaipuriya', branch: 'Govindgarh', stock: 7256 },
  { sno: 138, gss: 'Harota', branch: 'Govindgarh', stock: 1903 },
  { sno: 139, gss: 'Itawabhopji', branch: 'Govindgarh', stock: 8007 },
  { sno: 140, gss: 'Kishanpura', branch: 'Govindgarh', stock: 4420 },
  { sno: 141, gss: 'Loharwara-Govindgarh', branch: 'Govindgarh', stock: 6140 },
  { sno: 142, gss: 'Malikpur', branch: 'Govindgarh', stock: 7228 },
  { sno: 143, gss: 'Nangal Kalan', branch: 'Govindgarh', stock: 3090 },
  { sno: 144, gss: 'Sandarsar', branch: 'Govindgarh', stock: 6691 },
  { sno: 145, gss: 'Singod Kalan', branch: 'Govindgarh', stock: 8899 },
  { sno: 146, gss: 'Vimalpura', branch: 'Govindgarh', stock: 792 },
  { sno: 147, gss: 'Niwana', branch: 'Govindgarh', stock: 1160 },
  { sno: 148, gss: 'Muralipura', branch: 'Govindgarh', stock: 1193 },
  { sno: 149, gss: 'Kanwarpura-Govindgarh', branch: 'Govindgarh', stock: 9182 },
  { sno: 150, gss: 'Hathnoda', branch: 'Govindgarh', stock: 7819 },
  { sno: 151, gss: 'Khorabisal', branch: 'Harmara', stock: 1025 },
  { sno: 152, gss: 'Khorashyamdas', branch: 'Harmara', stock: 1471 },
  { sno: 153, gss: 'Nangalpurohitan', branch: 'Harmara', stock: 4369 },
  { sno: 154, gss: 'Nindar', branch: 'Harmara', stock: 8532 },
  { sno: 155, gss: 'Sevapura', branch: 'Harmara', stock: 2657 },
  { sno: 156, gss: 'Harmara', branch: 'Harmara', stock: 7429 },
  { sno: 157, gss: 'Hardattpura', branch: 'Harmara', stock: 1308 },
  { sno: 158, gss: 'Bhaoorthal', branch: 'Harmara', stock: 3154 },
  { sno: 159, gss: 'Phootlao', branch: 'J. Ramgarh', stock: 2776 },
  { sno: 160, gss: 'Aandhi', branch: 'J. Ramgarh', stock: 6695 },
  { sno: 161, gss: 'Dangarwara', branch: 'J. Ramgarh', stock: 6718 },
  { sno: 162, gss: 'Indragarh', branch: 'J. Ramgarh', stock: 815 },
  { sno: 163, gss: 'Kharkhda', branch: 'J. Ramgarh', stock: 3038 },
  { sno: 164, gss: 'Manota', branch: 'J. Ramgarh', stock: 8446 },
  { sno: 165, gss: 'Mathusula', branch: 'J. Ramgarh', stock: 6311 },
  { sno: 166, gss: 'Naila', branch: 'J. Ramgarh', stock: 8334 },
  { sno: 167, gss: 'Newar', branch: 'J. Ramgarh', stock: 2091 },
  { sno: 168, gss: 'Nimla', branch: 'J. Ramgarh', stock: 3175 },
  { sno: 169, gss: 'Raisar', branch: 'J. Ramgarh', stock: 7717 },
  { sno: 170, gss: 'Saipura', branch: 'J. Ramgarh', stock: 2936 },
  { sno: 171, gss: 'Thali-J Ramgarh', branch: 'J. Ramgarh', stock: 7616 },
  { sno: 172, gss: 'Tholai', branch: 'J. Ramgarh', stock: 2348 },
  { sno: 173, gss: 'Virasna', branch: 'J. Ramgarh', stock: 1403 },
  { sno: 174, gss: 'Lali', branch: 'J. Ramgarh', stock: 9153 },
  { sno: 175, gss: 'Paleda', branch: 'J. Ramgarh', stock: 7078 },
  { sno: 176, gss: 'Rampurawas-Ramgarh', branch: 'J. Ramgarh', stock: 2875 },
  { sno: 177, gss: 'Samred-Kalan', branch: 'J. Ramgarh', stock: 6878 },
  { sno: 178, gss: 'Gawali', branch: 'J. Ramgarh', stock: 9272 },
  { sno: 179, gss: 'Nangal Tulasidas', branch: 'J. Ramgarh', stock: 3366 },
  { sno: 180, gss: 'Kela ka bas', branch: 'J. Ramgarh', stock: 1169 },
  { sno: 181, gss: 'Bahalod', branch: 'J. Ramgarh', stock: 9294 },
  { sno: 182, gss: 'Raithal', branch: 'Jalsu', stock: 6900 },
  { sno: 183, gss: 'Anoppura', branch: 'Jalsu', stock: 8071 },
  { sno: 184, gss: 'Barna', branch: 'Jalsu', stock: 2922 },
  { sno: 185, gss: 'Gudha Surjan', branch: 'Jalsu', stock: 6496 },
  { sno: 186, gss: 'Devguda', branch: 'Jalsu', stock: 5774 },
  { sno: 187, gss: 'Jahota', branch: 'Jalsu', stock: 7304 },
  { sno: 188, gss: 'Jairampura', branch: 'Jalsu', stock: 9157 },
  { sno: 189, gss: 'Khnnipura', branch: 'Jalsu', stock: 8177 },
  { sno: 190, gss: 'Nangal Bichpari', branch: 'Jalsu', stock: 4436 },
  { sno: 191, gss: 'Radhakishanpura', branch: 'Jalsu', stock: 7855 },
  { sno: 192, gss: 'Sirsali', branch: 'Jalsu', stock: 8466 },
  { sno: 193, gss: 'Jaisinghpura-Jalsu', branch: 'Jalsu', stock: 7645 },
  { sno: 194, gss: 'Bhambhori', branch: 'Jhotwara', stock: 9217 },
  { sno: 195, gss: 'Boytawala', branch: 'Jhotwara', stock: 6353 },
  { sno: 196, gss: 'Durjniyawas', branch: 'Jhotwara', stock: 3291 },
  { sno: 197, gss: 'Bawri', branch: 'Jhotwara', stock: 6044 },
  { sno: 198, gss: 'Dhankya', branch: 'Jhotwara', stock: 7377 },
  { sno: 199, gss: 'Hathoj', branch: 'Jhotwara', stock: 5978 },
  { sno: 200, gss: 'Meenawala', branch: 'Jhotwara', stock: 4157 },
  { sno: 201, gss: 'Kalwar', branch: 'Jhotwara', stock: 3170 },
  { sno: 202, gss: 'Neemera-Jhotwara', branch: 'Jhotwara', stock: 6776 },
  { sno: 203, gss: 'Niwaru', branch: 'Jhotwara', stock: 9839 },
  { sno: 204, gss: 'Pachar', branch: 'Jhotwara', stock: 6937 },
  { sno: 205, gss: 'Sirsi', branch: 'Jhotwara', stock: 3088 },
  { sno: 206, gss: 'Siwar', branch: 'Jhotwara', stock: 9762 },
  { sno: 207, gss: 'Maheshwas', branch: 'Jhotwara', stock: 9779 },
  { sno: 208, gss: 'Mundiyaramsar', branch: 'Jhotwara', stock: 2717 },
  { sno: 209, gss: 'MUNDOTA', branch: 'Jhotwara', stock: 2094 },
  { sno: 210, gss: 'Rojda', branch: 'Jhotwara', stock: 2076 },
  { sno: 211, gss: 'Sarnachod', branch: 'Jhotwara', stock: 812 },
  { sno: 212, gss: 'Shyosinghpura', branch: 'Jhotwara', stock: 5041 },
  { sno: 213, gss: 'Achrol', branch: 'Kishanpole', stock: 5020 },
  { sno: 214, gss: 'Kant', branch: 'Kishanpole', stock: 9327 },
  { sno: 215, gss: 'Kasba Amber', branch: 'Kishanpole', stock: 6290 },
  { sno: 216, gss: 'Bhanpurkala', branch: 'Kishanpole', stock: 2020 },
  { sno: 217, gss: 'Labana', branch: 'Kishanpole', stock: 6469 },
  { sno: 218, gss: 'Rajpurwastala', branch: 'Kishanpole', stock: 2706 },
  { sno: 219, gss: 'Tala', branch: 'Kishanpole', stock: 5005 },
  { sno: 220, gss: 'Bilod', branch: 'Kishanpole', stock: 9376 },
  { sno: 221, gss: 'Dantala Meena', branch: 'Kishanpole', stock: 9022 },
  { sno: 222, gss: 'Nangal Susawatan', branch: 'Kishanpole', stock: 8629 },
  { sno: 223, gss: 'Khedaraniwas', branch: 'Kotkhawda', stock: 5046 },
  { sno: 224, gss: 'Theekariya Goojran', branch: 'Kotkhawda', stock: 7381 },
  { sno: 225, gss: 'Bapugav', branch: 'Kotkhawda', stock: 3772 },
  { sno: 226, gss: 'Dehhlala', branch: 'Kotkhawda', stock: 6602 },
  { sno: 227, gss: 'Mahadevpura', branch: 'Kotkhawda', stock: 746 },
  { sno: 228, gss: 'Dobla', branch: 'Kotkhawda', stock: 4171 },
  { sno: 229, gss: 'Garudwasi', branch: 'Kotkhawda', stock: 8520 },
  { sno: 230, gss: 'Harinarayanpura', branch: 'Kotkhawda', stock: 5806 },
  { sno: 231, gss: 'Kotkhawda', branch: 'Kotkhawda', stock: 1210 },
  { sno: 232, gss: 'Roopahedi', branch: 'Kotkhawda', stock: 2921 },
  { sno: 233, gss: 'Th. Meenan', branch: 'Kotkhawda', stock: 6495 },
  { sno: 234, gss: 'Radoli', branch: 'Kotkhawda', stock: 9582 },
  { sno: 235, gss: 'Ramnagar', branch: 'Kotkhawda', stock: 9415 },
  { sno: 236, gss: 'Dantil', branch: 'Kotputli', stock: 5937 },
  { sno: 237, gss: 'Dhadha', branch: 'Kotputli', stock: 9193 },
  { sno: 238, gss: 'Adrash/Chardada', branch: 'Kotputli', stock: 4892 },
  { sno: 239, gss: 'Amai', branch: 'Kotputli', stock: 2255 },
  { sno: 240, gss: 'Amarpura-Kotputali', branch: 'Kotputli', stock: 8840 },
  { sno: 241, gss: 'BANETHI', branch: 'Kotputli', stock: 3796 },
  { sno: 242, gss: 'Banar', branch: 'Kotputli', stock: 5797 },
  { sno: 243, gss: 'BERI BANDH', branch: 'Kotputli', stock: 8333 },
  { sno: 244, gss: 'Charturbhuj', branch: 'Kotputli', stock: 9756 },
  { sno: 245, gss: 'Chimanpura', branch: 'Kotputli', stock: 6370 },
  { sno: 246, gss: 'Goneda', branch: 'Kotputli', stock: 5913 },
  { sno: 247, gss: 'Gopalpura', branch: 'Kotputli', stock: 7656 },
  { sno: 248, gss: 'Gordhanpura', branch: 'Kotputli', stock: 8617 },
  { sno: 249, gss: 'Hansiyawas', branch: 'Kotputli', stock: 3176 },
  { sno: 250, gss: 'Kalyanpura', branch: 'Kotputli', stock: 9427 },
  { sno: 251, gss: 'Kanwarpura', branch: 'Kotputli', stock: 6280 },
  { sno: 252, gss: 'Khadab', branch: 'Kotputli', stock: 3919 },
  { sno: 253, gss: 'Malpura', branch: 'Kotputli', stock: 7517 },
  { sno: 254, gss: 'Pawana Aheer', branch: 'Kotputli', stock: 1625 },
  { sno: 255, gss: 'Putli', branch: 'Kotputli', stock: 8874 },
  { sno: 256, gss: 'Raikaranpura', branch: 'Kotputli', stock: 1642 },
  { sno: 257, gss: 'Rajnota', branch: 'Kotputli', stock: 1850 },
  { sno: 258, gss: 'Ramsinghpura', branch: 'Kotputli', stock: 9818 },
  { sno: 259, gss: 'shukla ka bas', branch: 'Kotputli', stock: 5181 },
  { sno: 260, gss: 'Sundarpura', branch: 'Kotputli', stock: 2799 },
  { sno: 261, gss: 'Sangteda', branch: 'Kotputli', stock: 2998 },
  { sno: 262, gss: 'Sarund', branch: 'Kotputli', stock: 2781 },
  { sno: 263, gss: 'Aantela', branch: 'Paota', stock: 4365 },
  { sno: 264, gss: 'Bhaislana', branch: 'Paota', stock: 3219 },
  { sno: 265, gss: 'Bhaloji', branch: 'Paota', stock: 7692 },
  { sno: 266, gss: 'Bhankri', branch: 'Paota', stock: 889 },
  { sno: 267, gss: 'Bhuribhdaj', branch: 'Paota', stock: 5422 },
  { sno: 268, gss: 'Jodhpura', branch: 'Paota', stock: 1024 },
  { sno: 269, gss: 'Kairodi', branch: 'Paota', stock: 8657 },
  { sno: 270, gss: 'Kujota', branch: 'Paota', stock: 3149 },
  { sno: 271, gss: 'Lada Ka was', branch: 'Paota', stock: 644 },
  { sno: 272, gss: 'Badnagar', branch: 'Paota', stock: 2061 },
  { sno: 273, gss: 'Bagawas Ahiran', branch: 'Paota', stock: 4183 },
  { sno: 274, gss: 'Bajrangpura', branch: 'Paota', stock: 2664 },
  { sno: 275, gss: 'Fatehpura Khurd', branch: 'Paota', stock: 5846 },
  { sno: 276, gss: 'Kairli', branch: 'Paota', stock: 2807 },
  { sno: 277, gss: 'Khelna', branch: 'Paota', stock: 7136 },
  { sno: 278, gss: 'Mandha', branch: 'Paota', stock: 2561 },
  { sno: 279, gss: 'Manjukot', branch: 'Paota', stock: 7794 },
  { sno: 280, gss: 'Panchudala', branch: 'Paota', stock: 922 },
  { sno: 281, gss: 'Paota', branch: 'Paota', stock: 2144 },
  { sno: 282, gss: 'Pragpura', branch: 'Paota', stock: 6450 },
  { sno: 283, gss: 'Shrikrishandwarika', branch: 'Paota', stock: 6355 },
  { sno: 284, gss: 'Sujat Nagar', branch: 'Paota', stock: 4157 },
  { sno: 285, gss: 'Taskola', branch: 'Paota', stock: 2966 },
  { sno: 286, gss: 'Torda', branch: 'Paota', stock: 8019 },
  { sno: 287, gss: 'Bhonawas', branch: 'Paota', stock: 9349 },
  { sno: 288, gss: 'Buchara', branch: 'Paota', stock: 8440 },
  { sno: 289, gss: 'Tulasipura', branch: 'Paota', stock: 1958 },
  { sno: 290, gss: 'Veer Tejaji Nagar', branch: 'Paota', stock: 2416 },
  { sno: 291, gss: 'Harsuliya', branch: 'Phagi', stock: 2009 },
  { sno: 292, gss: 'Mandi', branch: 'Phagi', stock: 3259 },
  { sno: 293, gss: 'Pahadiya', branch: 'Phagi', stock: 3480 },
  { sno: 294, gss: 'Adarsh Phagi', branch: 'Phagi', stock: 7990 },
  { sno: 295, gss: 'Bhankrota-Phagi', branch: 'Phagi', stock: 3727 },
  { sno: 296, gss: 'Bhojpura-Phagi', branch: 'Phagi', stock: 6710 },
  { sno: 297, gss: 'V Chakwara', branch: 'Phagi', stock: 5941 },
  { sno: 298, gss: 'Chandmakala', branch: 'Phagi', stock: 4777 },
  { sno: 299, gss: 'Chauru', branch: 'Phagi', stock: 3331 },
  { sno: 300, gss: 'Chittora', branch: 'Phagi', stock: 4769 },
  { sno: 301, gss: 'Dosra', branch: 'Phagi', stock: 4541 },
  { sno: 302, gss: 'Gohandi', branch: 'Phagi', stock: 3314 },
  { sno: 303, gss: 'Heerapura-Phagi', branch: 'Phagi', stock: 3666 },
  { sno: 304, gss: 'Jh. Bhojpura', branch: 'Phagi', stock: 8672 },
  { sno: 305, gss: 'Dabich', branch: 'Phagi', stock: 8880 },
  { sno: 306, gss: 'Ladana', branch: 'Phagi', stock: 3362 },
  { sno: 307, gss: 'Lasadiya', branch: 'Phagi', stock: 9680 },
  { sno: 308, gss: 'Didwata', branch: 'Phagi', stock: 8878 },
  { sno: 309, gss: 'Maindwas', branch: 'Phagi', stock: 9483 },
  { sno: 310, gss: 'Mandawri', branch: 'Phagi', stock: 2414 },
  { sno: 311, gss: 'Mandor', branch: 'Phagi', stock: 7015 },
  { sno: 312, gss: 'Mohanpura- Rajawatan', branch: 'Phagi', stock: 7977 },
  { sno: 313, gss: 'Jhadla', branch: 'Phagi', stock: 6466 },
  { sno: 314, gss: 'Mohabbatpura', branch: 'Phagi', stock: 5729 },
  { sno: 315, gss: 'Madhurajpura', branch: 'Phagi', stock: 2911 },
  { sno: 316, gss: 'Mohanpura Prathvisingh', branch: 'Phagi', stock: 2270 },
  { sno: 317, gss: 'parwan', branch: 'Phagi', stock: 5781 },
  { sno: 318, gss: 'Pipla', branch: 'Phagi', stock: 3933 },
  { sno: 319, gss: 'Renwal Manjhi', branch: 'Phagi', stock: 5900 },
  { sno: 320, gss: 'Rotwara', branch: 'Phagi', stock: 3495 },
  { sno: 321, gss: 'Nareda', branch: 'Phagi', stock: 3785 },
  { sno: 322, gss: 'Nimeda-Phagi', branch: 'Phagi', stock: 8438 },
  { sno: 323, gss: 'Ralawata', branch: 'Renwal', stock: 4010 },
  { sno: 324, gss: 'Dehara', branch: 'Renwal', stock: 7905 },
  { sno: 325, gss: 'Jobner', branch: 'Renwal', stock: 3229 },
  { sno: 326, gss: 'Badhal', branch: 'Renwal', stock: 3978 },
  { sno: 327, gss: 'Baghawas', branch: 'Renwal', stock: 5495 },
  { sno: 328, gss: 'Bansrikhurd', branch: 'Renwal', stock: 2521 },
  { sno: 329, gss: 'Bhaisawa', branch: 'Renwal', stock: 7623 },
  { sno: 330, gss: 'Bhojpurakala', branch: 'Renwal', stock: 9279 },
  { sno: 331, gss: 'Choti Dungri', branch: 'Renwal', stock: 3407 },
  { sno: 332, gss: 'Doongri Kalan', branch: 'Renwal', stock: 1774 },
  { sno: 333, gss: 'Gudaman', branch: 'Renwal', stock: 9216 },
  { sno: 334, gss: 'Harsoli-Renwal', branch: 'Renwal', stock: 7090 },
  { sno: 335, gss: 'Itawa', branch: 'Renwal', stock: 2886 },
  { sno: 336, gss: 'Jorpura', branch: 'Renwal', stock: 4034 },
  { sno: 337, gss: 'Karansar', branch: 'Renwal', stock: 3800 },
  { sno: 338, gss: 'Ki. Renwal', branch: 'Renwal', stock: 8982 },
  { sno: 339, gss: 'Lalasar', branch: 'Renwal', stock: 3646 },
  { sno: 340, gss: 'Loharwara-Renwal', branch: 'Renwal', stock: 2830 },
  { sno: 341, gss: 'Luniyawas-Renwal', branch: 'Renwal', stock: 3949 },
  { sno: 342, gss: 'Mu.Ranjitpura', branch: 'Renwal', stock: 7520 },
  { sno: 343, gss: 'Mundiya Garh', branch: 'Renwal', stock: 2384 },
  { sno: 344, gss: 'Murlipura-Renwal', branch: 'Renwal', stock: 919 },
  { sno: 345, gss: 'Nandri', branch: 'Renwal', stock: 8513 },
  { sno: 346, gss: 'Pachkodiya', branch: 'Renwal', stock: 8234 },
  { sno: 347, gss: 'Ramjipura', branch: 'Renwal', stock: 3949 },
  { sno: 348, gss: 'Surmalikpura', branch: 'Renwal', stock: 997 },
  { sno: 349, gss: 'Kheri Milak', branch: 'Renwal', stock: 5962 },
  { sno: 350, gss: 'Hingoniya', branch: 'Renwal', stock: 1172 },
  { sno: 351, gss: 'Dungarsi ka bas', branch: 'Renwal', stock: 7717 },
  { sno: 352, gss: 'Jorpura Jobner', branch: 'Renwal', stock: 881 },
  { sno: 353, gss: 'Kajipura', branch: 'Sambhar', stock: 5262 },
  { sno: 354, gss: 'Akoda', branch: 'Sambhar', stock: 4198 },
  { sno: 355, gss: 'Bhadwa', branch: 'Sambhar', stock: 6704 },
  { sno: 356, gss: 'Bichun', branch: 'Sambhar', stock: 5839 },
  { sno: 357, gss: 'Dyodi', branch: 'Sambhar', stock: 1819 },
  { sno: 358, gss: 'Gokulpura', branch: 'Sambhar', stock: 3523 },
  { sno: 359, gss: 'Hachukada', branch: 'Sambhar', stock: 8707 },
  { sno: 360, gss: 'Bhaislana-Sambhar', branch: 'Sambhar', stock: 4292 },
  { sno: 361, gss: 'Hirnoda', branch: 'Sambhar', stock: 815 },
  { sno: 362, gss: 'Kachroda', branch: 'Sambhar', stock: 4418 },
  { sno: 363, gss: 'Haripura-Sambhar', branch: 'Sambhar', stock: 6750 },
  { sno: 364, gss: 'Khandel', branch: 'Sambhar', stock: 2961 },
  { sno: 365, gss: 'Mandabhimsingh', branch: 'Sambhar', stock: 2034 },
  { sno: 366, gss: 'Mokhampura', branch: 'Sambhar', stock: 4259 },
  { sno: 367, gss: 'Nangal', branch: 'Sambhar', stock: 1764 },
  { sno: 368, gss: 'Narayana', branch: 'Sambhar', stock: 7844 },
  { sno: 369, gss: 'Norangpura', branch: 'Sambhar', stock: 8732 },
  { sno: 370, gss: 'Rojdi', branch: 'Sambhar', stock: 741 },
  { sno: 371, gss: 'Shadulpura', branch: 'Sambhar', stock: 4727 },
  { sno: 372, gss: 'Shrirampura', branch: 'Sambhar', stock: 987 },
  { sno: 373, gss: 'Shyamiyo ki dhani', branch: 'Sambhar', stock: 8740 },
  { sno: 374, gss: 'Sinodiya', branch: 'Sambhar', stock: 4450 },
  { sno: 375, gss: 'Sursinghpura', branch: 'Sambhar', stock: 2867 },
  { sno: 376, gss: 'Tejya ka bas', branch: 'Sambhar', stock: 5480 },
  { sno: 377, gss: 'Kheriram', branch: 'Sambhar', stock: 7222 },
  { sno: 378, gss: 'Bassinaga', branch: 'Sambhar', stock: 6770 },
  { sno: 379, gss: 'Bhapura', branch: 'Sanganer', stock: 7210 },
  { sno: 380, gss: 'Sanganer', branch: 'Sanganer', stock: 6823 },
  { sno: 381, gss: 'Sitapura', branch: 'Sanganer', stock: 9200 },
  { sno: 382, gss: 'Beelwa', branch: 'Sanganer', stock: 7891 },
  { sno: 383, gss: 'Kapoorawala', branch: 'Sanganer', stock: 6328 },
  { sno: 384, gss: 'Luniyawas-Sanganer', branch: 'Sanganer', stock: 4449 },
  { sno: 385, gss: 'Madau', branch: 'Sanganer', stock: 6391 },
  { sno: 386, gss: 'Mohanpura-Sanganer', branch: 'Sanganer', stock: 5168 },
  { sno: 387, gss: 'Muhana', branch: 'Sanganer', stock: 5106 },
  { sno: 388, gss: 'Shyopur', branch: 'Sanganer', stock: 1373 },
  { sno: 389, gss: 'Pawaliya', branch: 'Sanganer', stock: 8054 },
  { sno: 390, gss: 'Dadiya', branch: 'Sanganer', stock: 7697 },
  { sno: 391, gss: 'Bilandarpur', branch: 'Shahpura', stock: 7176 },
  { sno: 392, gss: 'Govindpurabasri', branch: 'Shahpura', stock: 7236 },
  { sno: 393, gss: 'Kariri', branch: 'Shahpura', stock: 3636 },
  { sno: 394, gss: 'Shahpura', branch: 'Shahpura', stock: 3031 },
  { sno: 395, gss: 'Ghasipura', branch: 'Shahpura', stock: 8411 },
  { sno: 396, gss: 'Khori', branch: 'Shahpura', stock: 6186 },
  { sno: 397, gss: 'Baba narayandas', branch: 'Shahpura', stock: 6118 },
  { sno: 398, gss: 'Barijori', branch: 'Shahpura', stock: 5085 },
  { sno: 399, gss: 'Kanwarpura Shahpura', branch: 'Shahpura', stock: 4595 },
  { sno: 400, gss: 'Manoharpur', branch: 'Shahpura', stock: 6967 },
  { sno: 401, gss: 'Hanutiya', branch: 'Shahpura', stock: 3814 },
  { sno: 402, gss: 'Radawas', branch: 'Shahpura', stock: 5494 },
  { sno: 403, gss: 'Saiwad', branch: 'Shahpura', stock: 6001 },
  { sno: 404, gss: 'Chharsa', branch: 'Shahpura', stock: 8851 },
  { sno: 405, gss: 'Devipura', branch: 'Shahpura', stock: 1560 },
  { sno: 406, gss: 'Devan', branch: 'Shahpura', stock: 3062 },
  { sno: 407, gss: 'Chandwaji', branch: 'Shahpura', stock: 2127 },
  { sno: 408, gss: 'Jaichandpura', branch: 'Shahpura', stock: 8199 },
  { sno: 409, gss: 'Nayan', branch: 'Shahpura', stock: 8135 },
  { sno: 410, gss: 'Nathawala', branch: 'Shahpura', stock: 967 },
  { sno: 411, gss: 'Nawalpura', branch: 'Shahpura', stock: 8861 },
  { sno: 412, gss: 'Amarsar', branch: 'Shahpura', stock: 3631 },
  { sno: 413, gss: 'Ajabpura', branch: 'Shahpura', stock: 2106 },
  { sno: 414, gss: 'Gathwari', branch: 'Shahpura', stock: 6930 },
  { sno: 415, gss: 'Lakher', branch: 'Shahpura', stock: 2989 },
  { sno: 416, gss: 'Bishangarh', branch: 'Shahpura', stock: 2294 },
  { sno: 417, gss: 'Beelpur', branch: 'Shahpura', stock: 7817 },
  { sno: 418, gss: 'Sirohi', branch: 'Shahpura', stock: 7984 },
  { sno: 419, gss: 'Shivsinghpura', branch: 'Shahpura', stock: 2108 },
  { sno: 420, gss: 'Let ka bas (M)', branch: 'Shahpura', stock: 1774 },
  { sno: 421, gss: 'Piplod Narayan', branch: 'Shahpura', stock: 7161 },
  { sno: 422, gss: 'Bhateri', branch: 'Tunga', stock: 3671 },
  { sno: 423, gss: 'Devganv', branch: 'Tunga', stock: 6123 },
  { sno: 424, gss: 'Garh', branch: 'Tunga', stock: 6512 },
  { sno: 425, gss: 'Kashipura', branch: 'Tunga', stock: 1009 },
  { sno: 426, gss: 'Khatepura', branch: 'Tunga', stock: 1711 },
  { sno: 427, gss: 'Lalgarh', branch: 'Tunga', stock: 2147 },
  { sno: 428, gss: 'Madhogarh', branch: 'Tunga', stock: 8723 },
  { sno: 429, gss: 'Rajpura', branch: 'Tunga', stock: 1167 },
  { sno: 430, gss: 'Tunga', branch: 'Tunga', stock: 2441 },
  { sno: 431, gss: 'Tungi', branch: 'Tunga', stock: 1572 },
  { sno: 432, gss: 'Jajekala', branch: 'Viratnagar', stock: 5177 },
  { sno: 433, gss: 'CHHAPUDA KHURD', branch: 'Viratnagar', stock: 9320 },
  { sno: 434, gss: 'GOVINDPURA DHABHAI', branch: 'Viratnagar', stock: 6020 },
  { sno: 435, gss: 'Beelwari', branch: 'Viratnagar', stock: 2712 },
  { sno: 436, gss: 'Bhabhru', branch: 'Viratnagar', stock: 5039 },
  { sno: 437, gss: 'Dudhiamloda', branch: 'Viratnagar', stock: 2657 },
  { sno: 438, gss: 'JAISINGHPURA-VIRATNAGAR', branch: 'Viratnagar', stock: 6807 },
  { sno: 439, gss: 'Jawanpura', branch: 'Viratnagar', stock: 3955 },
  { sno: 440, gss: 'JODHULA', branch: 'Viratnagar', stock: 9995 },
  { sno: 441, gss: 'Luhakana Kalan', branch: 'Viratnagar', stock: 7526 },
  { sno: 442, gss: 'Maid', branch: 'Viratnagar', stock: 8121 },
  { sno: 443, gss: 'Palri', branch: 'Viratnagar', stock: 9685 },
  { sno: 444, gss: 'Taiwdi', branch: 'Viratnagar', stock: 3837 },
  { sno: 445, gss: 'Talva', branch: 'Viratnagar', stock: 8181 },
  { sno: 446, gss: 'Viratnagar', branch: 'Viratnagar', stock: 2430 },
  { sno: 447, gss: 'Bagawas Chaurasi', branch: 'Viratnagar', stock: 5837 },
  { sno: 448, gss: 'Rampura-viratnagar', branch: 'Viratnagar', stock: 3518 },
  { sno: 449, gss: 'Gurjarpura', branch: 'Viratnagar', stock: 5093 },
  { sno: 450, gss: 'Kuhada', branch: 'Viratnagar', stock: 6667 },
  { sno: 451, gss: 'Khatolai', branch: 'Viratnagar', stock: 1709 },];

// ---------- 2. HELPER / LOOKUP FUNCTIONS ----------

function findFarmerById(farmerId) {
  return MOCK_EXCEL_FARMERS.find((f) => f.farmerId === farmerId) || null;
}

function findStockByGss(gssName) {
  return MOCK_EXCEL_GSS_STOCK.find((s) => s.gss === gssName) || null;
}

// Build the prioritised GSS dropdown list for a given farmer:
// 1) farmer's own assigned GSS (anchor, auto-selected)
// 2) every other GSS sharing the farmer's Branch Area (proximity group)
// 3) all remaining GSS, alphabetically (secondary group)
function buildGssOptions(farmer) {
  if (!farmer) return [];
  const all = MOCK_EXCEL_GSS_STOCK;
  const anchor = all.find((g) => g.gss === farmer.gss);
  const sameBranch = all
    .filter((g) => g.branch === farmer.branch && g.gss !== farmer.gss)
    .sort((a, b) => a.gss.localeCompare(b.gss));
  const others = all
    .filter((g) => g.branch !== farmer.branch)
    .sort((a, b) => a.gss.localeCompare(b.gss));

  const ordered = [];
  if (anchor) ordered.push({ ...anchor, group: 'anchor' });
  sameBranch.forEach((g) => ordered.push({ ...g, group: 'proximity' }));
  others.forEach((g) => ordered.push({ ...g, group: 'alphabetical' }));
  return ordered;
}

// Allocation formula: half a bag per Bigha, capped by live stock, capped at 10
function computeAllowedBags(farmer, gssStock) {
  if (!farmer || !gssStock) return 0;
  const landBased = Math.floor(farmer.land * 0.5);
  return Math.max(0, Math.min(landBased, gssStock.stock, 10));
}

function deriveTokenNo(farmerId) {
  const seed = parseInt(farmerId.slice(-4), 10);
  const n = 1000 + ((seed * 31 + 4082) % 8999);
  return `U-${n}`;
}

// ---------- 3. BILINGUAL STRINGS ----------

const STRINGS = {
  hi: {
    appName: 'किसानसेवा',
    chooseLang: 'भाषा चुनें',
    hindi: 'हिन्दी',
    english: 'English',
    chooseRole: 'अपनी भूमिका चुनें',
    farmer: 'किसान',
    official: 'पंचायत अधिकारी',
    back: '← पीछे',
    loginTitle: 'किसान आईडी लॉगिन',
    mobileLabel: '🆔 किसान आईडी',
    mobilePlaceholder: '11-अंकों की किसान आईडी दर्ज करें',
    sendOtp: 'OTP भेजें',
    farmerNotFound: 'यह किसान आईडी रिकॉर्ड में नहीं मिली। कृपया जांचें और पुनः प्रयास करें।',
    otpLabel: 'OTP दर्ज करें',
    otpSubtext: 'OTP 5 मिनट के लिए मान्य है',
    verify: 'सत्यापित करें',
    resend: 'पुनः भेजें',
    resendIn: 'सेकंड में पुनः भेजें',
    welcomeBack: 'नमस्ते',
    yourAllocation: 'आपका आबंटन',
    sacks: 'बोरी',
    inStock: 'स्टॉक उपलब्ध',
    outOfStock: 'स्टॉक उपलब्ध नहीं',
    bookSlot: 'स्लॉट बुक करें',
    viewToken: 'टोकन देखें',
    booked: 'बुक किया गया',
    fulfilled: 'यूरिया वितरित',
    selectGss: 'अपना GSS केंद्र चुनें',
    gssAnchorTag: '(आपका केंद्र)',
    gssProximityTag: '(निकटतम शाखा)',
    liveStock: 'उपलब्ध स्टॉक',
    allowedBags: 'अनुमत बोरी',
    outOfStockBanner: '🔴 यूरिया उपलब्ध नहीं है',
    selectDay: 'दिन चुनें',
    selectSlot: 'समय स्लॉट चुनें',
    slotFull: 'स्लॉट भरा हुआ',
    confirmBooking: 'बुकिंग की पुष्टि करें',
    pleaseSelectSlot: 'कृपया एक स्लॉट चुनें',
    bookingConfirmed: 'बुकिंग पुष्ट हुई!',
    tokenNumber: 'टोकन संख्या',
    appointment: 'नियुक्ति',
    tapToScan: 'स्कैन के लिए टैप करें',
    claimed: 'दावा किया गया',
    claimedSub: 'यह टोकन उपयोग हो चुका है',
    verified: 'सत्यापित',
    share: 'साझा करें',
    save: 'सहेजें',
    officialLoginTitle: 'अधिकारी लॉगिन',
    enterPin: 'PIN दर्ज करें',
    wrongPin: 'गलत PIN',
    stockOverride: 'लाइव स्टॉक ओवरराइड',
    slotCapacity: 'स्लॉट क्षमता प्रबंधन',
    verificationLog: 'सत्यापन लॉग',
    totalBooked: 'कुल बुक',
    name: 'नाम',
    landRecord: 'भूमि रिकॉर्ड (बीघा)',
    gssArea: 'GSS क्षेत्र',
    branchArea: 'शाखा क्षेत्र',
  },
  en: {
    appName: 'KisanSeva',
    chooseLang: 'Choose Language',
    hindi: 'हिन्दी',
    english: 'English',
    chooseRole: 'Select Your Role',
    farmer: 'Farmer',
    official: 'Panchayat Official',
    back: '← Back',
    loginTitle: 'Farmer ID Login',
    mobileLabel: '🆔 Farmer ID',
    mobilePlaceholder: 'Enter 11-digit Farmer ID',
    sendOtp: 'Send OTP',
    farmerNotFound: 'This Farmer ID was not found in our records. Please check and try again.',
    otpLabel: 'Enter OTP',
    otpSubtext: 'OTP valid for 5 minutes',
    verify: 'Verify',
    resend: 'Resend',
    resendIn: 's to resend',
    welcomeBack: 'Welcome',
    yourAllocation: 'Your Allocation',
    sacks: 'sacks',
    inStock: 'In Stock',
    outOfStock: 'Out of Stock',
    bookSlot: 'Book Slot',
    viewToken: 'View Token',
    booked: 'Booked',
    fulfilled: 'Urea Distributed',
    selectGss: 'Select Your GSS Centre',
    gssAnchorTag: '(Your Centre)',
    gssProximityTag: '(Nearby Branch)',
    liveStock: 'Live Stock',
    allowedBags: 'Allowed Sacks',
    outOfStockBanner: '🔴 Urea Not Available',
    selectDay: 'Select Day',
    selectSlot: 'Select Time Slot',
    slotFull: 'Slot Full',
    confirmBooking: 'Confirm Booking',
    pleaseSelectSlot: 'Please select a slot',
    bookingConfirmed: 'Booking Confirmed!',
    tokenNumber: 'Token Number',
    appointment: 'Appointment',
    tapToScan: 'TAP TO SCAN',
    claimed: 'CLAIMED',
    claimedSub: 'This token has already been used',
    verified: 'Verified',
    share: 'Share',
    save: 'Save',
    officialLoginTitle: 'Official Login',
    enterPin: 'Enter PIN',
    wrongPin: 'Wrong PIN',
    stockOverride: 'Live Stock Override',
    slotCapacity: 'Slot Capacity Management',
    verificationLog: 'Verification Log',
    totalBooked: 'Total Booked',
    name: 'Name',
    landRecord: 'Land Record (Bigha)',
    gssArea: 'GSS Area',
    branchArea: 'Branch Area',
  },
};

const SLOT_LABELS = ['09–11', '11–13', '14–16', '16–18'];
const DEFAULT_CAPACITIES = [18, 18, 18, 18];
const OFFICIAL_PIN = '1234';
const OTP_RESEND_DELAY = 120;

function generateSlotDays(slotCapacities) {
  const days = [];
  const today = new Date();
  for (let d = 0; d < 3; d++) {
    const date = new Date(today);
    date.setDate(today.getDate() + d);
    const slots = SLOT_LABELS.map((label, i) => {
      const total = slotCapacities[i];
      const remaining = Math.max(0, total - (3 + i * 2 + d));
      return {
        id: `d${d}-s${i}`,
        start: label.split('–')[0],
        end: label.split('–')[1],
        total,
        remaining,
        isFull: remaining === 0,
      };
    });
    days.push({
      dayIndex: d,
      label: d === 0 ? 'Today' : d === 1 ? 'Tomorrow' : 'Day 3',
      date: date.toLocaleDateString('en-IN', { day: '2-digit', month: 'short' }),
      slots,
    });
  }
  return days;
}

const UreaSackIcon = ({ size = 28, color = '#2D7A3A' }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none">
    <path
      d="M6 3h12l1 4-2 13a1 1 0 0 1-1 1H8a1 1 0 0 1-1-1L5 7l1-4z"
      fill={color}
      opacity="0.15"
    />
    <path
      d="M6 3h12l1 4-2 13a1 1 0 0 1-1 1H8a1 1 0 0 1-1-1L5 7l1-4z"
      stroke={color}
      strokeWidth="1.5"
    />
    <path d="M5 7h14" stroke={color} strokeWidth="1.5" />
    <path d="M9 11h6M9 14h6M9 17h6" stroke={color} strokeWidth="1.2" opacity="0.7" />
  </svg>
);

const QRPlaceholder = ({ size = 140, onTap, locked }) => {
  const cells = [];
  for (let r = 0; r < 9; r++) {
    for (let c = 0; c < 9; c++) {
      const isFinder =
        (r < 3 && c < 3) || (r < 3 && c > 5) || (r > 5 && c < 3);
      const fill = isFinder ? (r === 1 || c === 1 ? '#fff' : '#0D2137') : Math.random() > 0.5 ? '#0D2137' : '#fff';
      cells.push(
        <rect
          key={`${r}-${c}`}
          x={c * (size / 9)}
          y={r * (size / 9)}
          width={size / 9}
          height={size / 9}
          fill={fill}
        />
      );
    }
  }
  return (
    <div
      onClick={onTap}
      style={{
        position: 'relative',
        width: size,
        height: size,
        margin: '0 auto',
        cursor: locked ? 'default' : 'pointer',
        borderRadius: 10,
        overflow: 'hidden',
        boxShadow: '0 2px 8px rgba(0,0,0,0.15)',
      }}
    >
      <svg width={size} height={size}>
        <rect width={size} height={size} fill="#fff" />
        {cells}
      </svg>
      {!locked && (
        <div
          style={{
            position: 'absolute',
            inset: 0,
            background: 'rgba(21,101,168,0.55)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            color: '#fff',
            fontWeight: 800,
            fontSize: 13,
            letterSpacing: 1,
            textAlign: 'center',
          }}
        >
          TAP TO SCAN
        </div>
      )}
      {locked && (
        <div
          style={{
            position: 'absolute',
            inset: 0,
            background: 'rgba(96,125,139,0.75)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            fontSize: 40,
            color: '#fff',
          }}
        >
          ✓
        </div>
      )}
    </div>
  );
};
// ---------- 4. SCREENS ----------

function LanguageScreen({ onSelect }) {
  const [selected, setSelected] = useState(null);
  const pick = (code) => {
    setSelected(code);
    setTimeout(() => onSelect(code), 220);
  };
  return (
    <div style={styles.screen}>
      <div style={{ textAlign: 'center', marginTop: 40, marginBottom: 32 }}>
        <div
          style={{
            width: 84,
            height: 84,
            borderRadius: 20,
            background: '#2D7A3A',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            margin: '0 auto 14px',
          }}
        >
          <UreaSackIcon size={46} color="#fff" />
        </div>
        <div style={{ fontSize: 24, fontWeight: 800, color: '#1a1a1a' }}>किसानसेवा</div>
        <div style={{ fontSize: 13, color: '#777', marginTop: 2 }}>KisanSeva</div>
      </div>
      <div style={{ borderTop: '1px solid #E0DDD4', margin: '0 24px 24px' }} />
      {['hi', 'en'].map((code) => (
        <button
          key={code}
          onClick={() => pick(code)}
          style={{
            ...styles.langButton,
            borderColor: selected === code ? '#2D7A3A' : '#E0DDD4',
            background: selected === code ? '#F0F8F2' : '#fff',
          }}
        >
          <span
            style={{
              width: 22,
              height: 22,
              borderRadius: '50%',
              border: `2px solid ${selected === code ? '#2D7A3A' : '#ccc'}`,
              background: selected === code ? '#2D7A3A' : 'transparent',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              marginRight: 14,
              flexShrink: 0,
            }}
          >
            {selected === code && (
              <svg width="12" height="12" viewBox="0 0 24 24">
                <path d="M5 13l4 4L19 7" stroke="#fff" strokeWidth="3" fill="none" />
              </svg>
            )}
          </span>
          <span style={{ fontSize: 18, fontWeight: 700, color: '#222' }}>
            {code === 'hi' ? 'हिन्दी' : 'English'}
          </span>
        </button>
      ))}
    </div>
  );
}

function RoleScreen({ S, onSelect, onBack }) {
  return (
    <div style={styles.screen}>
      <BackBar onBack={onBack} label={S.back} />
      <h2 style={styles.h2}>{S.chooseRole}</h2>
      <button
        onClick={() => onSelect('farmer')}
        style={{ ...styles.roleCard, borderColor: '#2D7A3A', background: '#E8F5EB' }}
      >
        <UreaSackIcon size={32} />
        <span style={{ fontSize: 19, fontWeight: 700, marginLeft: 14, flex: 1, textAlign: 'left' }}>
          {S.farmer}
        </span>
        <span style={{ fontSize: 22, color: '#2D7A3A' }}>›</span>
      </button>
      <button
        onClick={() => onSelect('official')}
        style={{ ...styles.roleCard, borderColor: '#1565A8', background: '#E6F0FB' }}
      >
        <span style={{ fontSize: 28 }}>🛡️</span>
        <span style={{ fontSize: 19, fontWeight: 700, marginLeft: 14, flex: 1, textAlign: 'left' }}>
          {S.official}
        </span>
        <span style={{ fontSize: 22, color: '#1565A8' }}>›</span>
      </button>
    </div>
  );
}

function LoginScreen({ S, onVerified, onBack }) {
  const [farmerId, setFarmerId] = useState('');
  const [otpSent, setOtpSent] = useState(false);
  const [otp, setOtp] = useState('');
  const [countdown, setCountdown] = useState(OTP_RESEND_DELAY);
  const [idError, setIdError] = useState('');
  const [otpError, setOtpError] = useState('');
  const [matchedFarmer, setMatchedFarmer] = useState(null);
  const timerRef = useRef(null);

  useEffect(() => {
    if (otpSent && countdown > 0) {
      timerRef.current = setInterval(() => {
        setCountdown((c) => (c > 0 ? c - 1 : 0));
      }, 1000);
    }
    return () => clearInterval(timerRef.current);
  }, [otpSent]);

  const handleIdChange = (e) => {
    const digits = e.target.value.replace(/\D/g, '').slice(0, 11);
    setFarmerId(digits);
    setIdError('');
  };

  const handleSendOtp = () => {
    if (farmerId.length !== 11) {
      setIdError(S.mobilePlaceholder);
      return;
    }
    const farmer = findFarmerById(farmerId);
    if (!farmer) {
      setIdError(S.farmerNotFound);
      return;
    }
    setMatchedFarmer(farmer);
    setOtpSent(true);
    setCountdown(OTP_RESEND_DELAY);
  };

  const handleResend = () => {
    setOtp('');
    setOtpError('');
    setCountdown(OTP_RESEND_DELAY);
    clearInterval(timerRef.current);
    timerRef.current = setInterval(() => {
      setCountdown((c) => (c > 0 ? c - 1 : 0));
    }, 1000);
  };

  const handleVerify = () => {
    if (otp.length !== 4) {
      setOtpError('Enter 4-digit OTP');
      return;
    }
    onVerified(matchedFarmer);
  };

  return (
    <div style={styles.screen}>
      <BackBar onBack={onBack} label={S.back} />
      <h2 style={styles.h2}>{S.loginTitle}</h2>

      <label style={styles.label}>{S.mobileLabel}</label>
      <input
        type="tel"
        inputMode="numeric"
        value={farmerId}
        disabled={otpSent}
        onChange={handleIdChange}
        placeholder={S.mobilePlaceholder}
        style={{ ...styles.input, opacity: otpSent ? 0.6 : 1 }}
      />
      {idError && <div style={styles.errorText}>{idError}</div>}

      {!otpSent && (
        <button onClick={handleSendOtp} style={styles.primaryBtn}>
          {S.sendOtp}
        </button>
      )}

      {otpSent && (
        <>
          <div style={{ borderTop: '1px solid #E0DDD4', margin: '20px 0' }} />
          <div
            style={{
              background: '#F0F8F2',
              border: '1px solid #2D7A3A',
              borderRadius: 10,
              padding: '10px 14px',
              marginBottom: 16,
              fontSize: 13,
              color: '#2D7A3A',
            }}
          >
            ✓ {matchedFarmer.name} · {matchedFarmer.gss} ({matchedFarmer.branch})
          </div>
          <label style={styles.label}>{S.otpLabel}</label>
          <input
            type="tel"
            inputMode="numeric"
            value={otp}
            onChange={(e) => {
              setOtp(e.target.value.replace(/\D/g, '').slice(0, 4));
              setOtpError('');
            }}
            placeholder="••••"
            style={styles.input}
          />
          {otpError && <div style={styles.errorText}>{otpError}</div>}
          <div style={{ fontSize: 12, color: '#888', marginTop: 6 }}>{S.otpSubtext}</div>

          <button onClick={handleVerify} style={styles.primaryBtn}>
            {S.verify}
          </button>

          <div style={{ textAlign: 'center', marginTop: 14 }}>
            {countdown > 0 ? (
              <span style={{ color: '#aaa', fontSize: 14, cursor: 'not-allowed' }}>
                {S.resend} {countdown}{S.resendIn}
              </span>
            ) : (
              <span
                onClick={handleResend}
                style={{ color: '#2D7A3A', fontSize: 14, fontWeight: 700, cursor: 'pointer' }}
              >
                {S.resend}
              </span>
            )}
          </div>
        </>
      )}
    </div>
  );
}

function GssSelectionScreen({ S, farmer, slotCapacities, gssOverrides, onConfirm, onBack }) {
  const options = buildGssOptions(farmer);
  const defaultGss = options.length ? options[0].gss : null;
  const [selectedGss, setSelectedGss] = useState(defaultGss);

  const liveStock = (gssName) => {
    const ov = gssOverrides[gssName];
    const base = findStockByGss(gssName);
    return ov !== undefined ? ov : base ? base.stock : 0;
  };

  const stockNow = liveStock(selectedGss);
  const allowedBags = computeAllowedBags(farmer, { stock: stockNow });
  const isOut = stockNow === 0 || allowedBags === 0;

  return (
    <div style={styles.screen}>
      <BackBar onBack={onBack} label={S.back} />
      <h2 style={styles.h2}>{S.selectGss}</h2>

      <label style={styles.label}>{S.gssArea}</label>
      <select
        value={selectedGss || ''}
        onChange={(e) => setSelectedGss(e.target.value)}
        style={styles.select}
      >
        {options.map((g) => (
          <option key={g.gss} value={g.gss}>
            {g.gss} — {g.branch}
            {g.group === 'anchor' ? ` ${S.gssAnchorTag}` : g.group === 'proximity' ? ` ${S.gssProximityTag}` : ''}
          </option>
        ))}
      </select>

      <div
        style={{
          marginTop: 18,
          border: `2px solid ${isOut ? '#C0392B' : '#2D7A3A'}`,
          borderRadius: 12,
          padding: 16,
          background: isOut ? '#FDEDEC' : '#F0F8F2',
        }}
      >
        <Row label={S.landRecord} value={`${farmer.land} bigha`} />
        <Row label={S.liveStock} value={`${stockNow} ${S.sacks}`} />
        <Row label={S.allowedBags} value={isOut ? '—' : `${allowedBags} ${S.sacks}`} bold />
      </div>

      {isOut ? (
        <div style={{ ...styles.outOfStockBanner }}>{S.outOfStockBanner}</div>
      ) : (
        <button
          onClick={() => onConfirm({ gss: selectedGss, allowedBags })}
          style={styles.primaryBtn}
        >
          {S.bookSlot}
        </button>
      )}
    </div>
  );
}

function Row({ label, value, bold }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', padding: '4px 0' }}>
      <span style={{ fontSize: 14, color: '#666' }}>{label}</span>
      <span style={{ fontSize: bold ? 18 : 14, fontWeight: bold ? 800 : 600, color: bold ? '#2D7A3A' : '#222' }}>
        {value}
      </span>
    </div>
  );
}

function SlotSelectionScreen({ S, slotCapacities, gssBooking, onConfirmed, onBack }) {
  const [selectedDay, setSelectedDay] = useState(0);
  const [selectedSlot, setSelectedSlot] = useState(null);
  const [confirming, setConfirming] = useState(false);
  const [showError, setShowError] = useState(false);

  const days = generateSlotDays(slotCapacities);
  const day = days[selectedDay];

  const handleConfirm = () => {
    if (!selectedSlot) {
      setShowError(true);
      return;
    }
    setConfirming(true);
    setTimeout(() => {
      const slot = day.slots.find((s) => s.id === selectedSlot);
      onConfirmed({
        slotDate: day.date,
        slotLabel: day.label,
        slotTime: `${slot.start}–${slot.end}`,
        bookedOn: new Date().toLocaleString('en-IN'),
        gss: gssBooking.gss,
        allowedBags: gssBooking.allowedBags,
      });
    }, 600);
  };

  return (
    <div style={styles.screen}>
      <BackBar onBack={onBack} label={S.back} />
      <h2 style={styles.h2}>{S.selectSlot}</h2>

      <div style={{ display: 'flex', gap: 8, marginBottom: 18 }}>
        {days.map((d) => (
          <button
            key={d.dayIndex}
            onClick={() => {
              setSelectedDay(d.dayIndex);
              setSelectedSlot(null);
            }}
            style={{
              flex: 1,
              padding: '10px 4px',
              borderRadius: 10,
              border: `2px solid ${selectedDay === d.dayIndex ? '#1565A8' : '#E0DDD4'}`,
              background: selectedDay === d.dayIndex ? '#E6F0FB' : '#fff',
              fontWeight: 700,
              fontSize: 13,
              cursor: 'pointer',
            }}
          >
            <div>{d.label}</div>
            <div style={{ fontSize: 11, color: '#777' }}>{d.date}</div>
          </button>
        ))}
      </div>

      {day.slots.map((slot) => {
        const ratio = slot.total > 0 ? slot.remaining / slot.total : 0;
        const color = slot.isFull ? '#E53935' : ratio <= 0.3 ? '#FB8C00' : '#2E7D32';
        const selected = selectedSlot === slot.id;
        return (
          <div
            key={slot.id}
            onClick={() => !slot.isFull && setSelectedSlot(slot.id)}
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              padding: '14px 16px',
              marginBottom: 10,
              borderRadius: 12,
              border: selected ? '2px solid #2D7A3A' : '1px solid #E0DDD4',
              borderLeft: selected ? '4px solid #2D7A3A' : '1px solid #E0DDD4',
              opacity: slot.isFull ? 0.72 : 1,
              pointerEvents: slot.isFull ? 'none' : 'auto',
              cursor: slot.isFull ? 'default' : 'pointer',
              background: selected ? '#F0F8F2' : '#fff',
            }}
          >
            <div>
              <div style={{ fontWeight: 700, fontSize: 15 }}>{slot.start} – {slot.end}</div>
              <div style={{ fontSize: 12, color }}>
                {slot.isFull ? S.slotFull : `${slot.remaining}/${slot.total} ${S.sacks}`}
              </div>
            </div>
            <span
              style={{
                width: 14,
                height: 14,
                borderRadius: '50%',
                background: color,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              {selected && <span style={{ width: 6, height: 6, background: '#fff', borderRadius: '50%' }} />}
            </span>
          </div>
        );
      })}

      {showError && !selectedSlot && (
        <div style={styles.errorText}>{S.pleaseSelectSlot}</div>
      )}

      <button onClick={handleConfirm} disabled={confirming} style={styles.primaryBtn}>
        {confirming ? '...' : S.confirmBooking}
      </button>
    </div>
  );
}

function DashboardScreen({ S, farmer, isBooked, bookingDetails, isFulfilled, onBookSlot, onViewToken }) {
  return (
    <div style={styles.screen}>
      <div
        style={{
          background: 'linear-gradient(135deg,#1565A8,#1E88C8)',
          borderRadius: 16,
          padding: 20,
          color: '#fff',
          marginBottom: 18,
        }}
      >
        <div style={{ fontSize: 13, opacity: 0.85 }}>{S.welcomeBack},</div>
        <div style={{ fontSize: 20, fontWeight: 800 }}>{farmer.name}</div>
        <div style={{ fontSize: 12, opacity: 0.8, marginTop: 2 }}>
          {farmer.gss} · {farmer.branch}
        </div>
        <div style={{ display: 'flex', alignItems: 'center', marginTop: 14, gap: 8 }}>
          <UreaSackIcon size={22} color="#fff" />
          <span style={{ fontSize: 14 }}>
            {S.yourAllocation}: <strong>{bookingDetails ? bookingDetails.allowedBags : '—'} {S.sacks}</strong>
          </span>
        </div>
      </div>

      {!isBooked && (
        <button onClick={onBookSlot} style={styles.primaryBtn}>
          <UreaSackIcon size={18} color="#fff" /> &nbsp;{S.bookSlot}
        </button>
      )}

      {isBooked && (
        <>
          <div
            style={{
              background: isFulfilled ? '#EFEBE9' : '#F0F8F2',
              border: `1px solid ${isFulfilled ? '#8D6E63' : '#2D7A3A'}`,
              borderRadius: 12,
              padding: 14,
              marginBottom: 14,
            }}
          >
            <div style={{ fontWeight: 800, color: isFulfilled ? '#6D4C41' : '#2D7A3A', marginBottom: 4 }}>
              {isFulfilled ? `✓ ${S.fulfilled}` : `✓ ${S.booked}`}
            </div>
            <div style={{ fontSize: 13, color: '#555' }}>
              {bookingDetails.slotLabel} · {bookingDetails.slotTime} · {bookingDetails.gss}
            </div>
          </div>
          <button onClick={onViewToken} style={{ ...styles.primaryBtn, background: '#1565A8' }}>
            {S.viewToken}
          </button>
        </>
      )}
    </div>
  );
}

function TokenScreen({ S, farmer, bookingDetails, isFulfilled, onBack }) {
  const [showScanDialog, setShowScanDialog] = useState(false);
  const tokenNo = deriveTokenNo(farmer.farmerId);

  return (
    <div style={styles.screen}>
      <BackBar onBack={onBack} label={S.back} />
      <div
        style={{
          borderRadius: 16,
          overflow: 'hidden',
          boxShadow: '0 4px 16px rgba(0,0,0,0.12)',
          filter: isFulfilled ? 'grayscale(35%)' : 'none',
          opacity: isFulfilled ? 0.88 : 1,
          position: 'relative',
        }}
      >
        <div
          style={{
            background: isFulfilled
              ? 'linear-gradient(135deg,#546E7A,#607D8B)'
              : 'linear-gradient(135deg,#1565A8,#1E88C8)',
            padding: 18,
            color: '#fff',
          }}
        >
          <div style={{ fontSize: 12, opacity: 0.85 }}>{S.tokenNumber}</div>
          <div style={{ fontSize: 44, fontWeight: 900, letterSpacing: 1 }}>{tokenNo}</div>
          <div
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 6,
              background: isFulfilled ? '#616161' : '#27AE60',
              padding: '4px 10px',
              borderRadius: 20,
              fontSize: 12,
              fontWeight: 700,
              marginTop: 8,
            }}
          >
            {isFulfilled ? S.fulfilled : `● ${S.verified}`}
          </div>
        </div>

        <div style={{ background: '#fff', padding: 18, position: 'relative' }}>
          {isFulfilled && (
            <div
              style={{
                position: 'absolute',
                top: 30,
                left: -30,
                width: '160%',
                background: 'rgba(192,57,43,0.85)',
                color: '#fff',
                textAlign: 'center',
                fontWeight: 900,
                fontSize: 18,
                padding: '6px 0',
                transform: 'rotate(-35deg)',
                letterSpacing: 2,
              }}
            >
              {S.claimed}
              <div style={{ fontSize: 10, fontWeight: 500 }}>{S.claimedSub}</div>
            </div>
          )}

          <Row label={S.name} value={farmer.name} />
          <Row label={S.gssArea} value={`${bookingDetails.gss}`} />
          <Row label={S.appointment} value={`${bookingDetails.slotLabel} · ${bookingDetails.slotTime}`} bold />
          <Row label={S.allowedBags} value={`${bookingDetails.allowedBags} ${S.sacks}`} bold />

          <div style={{ margin: '18px 0' }}>
            <QRPlaceholder
              onTap={() => !isFulfilled && setShowScanDialog(true)}
              locked={isFulfilled}
            />
          </div>

          <div style={{ display: 'flex', gap: 10 }}>
            <button
              disabled={isFulfilled}
              style={{
                flex: 1,
                padding: 10,
                borderRadius: 10,
                border: 'none',
                background: '#25D366',
                color: '#fff',
                fontWeight: 700,
                opacity: isFulfilled ? 0.5 : 1,
                cursor: isFulfilled ? 'not-allowed' : 'pointer',
              }}
            >
              {S.share}
            </button>
            <button
              disabled={isFulfilled}
              style={{
                flex: 1,
                padding: 10,
                borderRadius: 10,
                border: 'none',
                background: '#1565A8',
                color: '#fff',
                fontWeight: 700,
                opacity: isFulfilled ? 0.5 : 1,
                cursor: isFulfilled ? 'not-allowed' : 'pointer',
              }}
            >
              {S.save}
            </button>
          </div>
        </div>
      </div>

      {showScanDialog && (
        <div
          onClick={() => setShowScanDialog(false)}
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(0,0,0,0.4)',
            display: 'flex',
            alignItems: 'flex-end',
            justifyContent: 'center',
            zIndex: 50,
          }}
        >
          <div
            onClick={(e) => e.stopPropagation()}
            style={{ background: '#fff', borderRadius: '20px 20px 0 0', padding: 24, width: '100%', maxWidth: 420 }}
          >
            <div style={{ fontWeight: 800, marginBottom: 8 }}>Official Verification (Demo)</div>
            <div style={{ fontSize: 13, color: '#666' }}>
              In production this opens the camera and validates the signed QR payload. Token: {tokenNo}
            </div>
            <button onClick={() => setShowScanDialog(false)} style={{ ...styles.primaryBtn, marginTop: 16 }}>
              Close
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

function OfficialLoginScreen({ S, onVerified, onBack }) {
  const [pin, setPin] = useState('');
  const [error, setError] = useState(false);
  const [shake, setShake] = useState(false);

  const press = (d) => {
    const next = (pin + d).slice(0, 4);
    setPin(next);
    if (next.length === 4) {
      if (next === OFFICIAL_PIN) {
        onVerified();
      } else {
        setError(true);
        setShake(true);
        setTimeout(() => {
          setPin('');
          setShake(false);
        }, 600);
      }
    }
  };

  return (
    <div style={{ ...styles.screen, background: '#0D2137', minHeight: '100vh', color: '#fff' }}>
      <div onClick={onBack} style={{ color: '#9FB8D0', fontSize: 14, marginBottom: 24, cursor: 'pointer' }}>
        {S.back}
      </div>
      <h2 style={{ ...styles.h2, color: '#fff', textAlign: 'center' }}>{S.officialLoginTitle}</h2>
      <div style={{ fontSize: 13, color: '#9FB8D0', textAlign: 'center', marginBottom: 24 }}>
        {S.enterPin} {error && <span style={{ color: '#E57373' }}>· {S.wrongPin}</span>}
      </div>
      <div
        style={{
          display: 'flex',
          gap: 14,
          justifyContent: 'center',
          marginBottom: 30,
          transform: shake ? 'translateX(8px)' : 'none',
          transition: 'transform 0.1s',
        }}
      >
        {[0, 1, 2, 3].map((i) => (
          <span
            key={i}
            style={{
              width: 16,
              height: 16,
              borderRadius: '50%',
              background: i < pin.length ? (error ? '#E57373' : '#4FC3F7') : 'transparent',
              border: '2px solid #4FC3F7',
            }}
          />
        ))}
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 14, maxWidth: 280, margin: '0 auto' }}>
        {['1', '2', '3', '4', '5', '6', '7', '8', '9', '', '0', '⌫'].map((k, i) => (
          <button
            key={i}
            onClick={() => {
              if (k === '⌫') setPin(pin.slice(0, -1));
              else if (k !== '') press(k);
            }}
            style={{
              padding: '18px 0',
              borderRadius: 14,
              border: 'none',
              background: k === '' ? 'transparent' : '#16314D',
              color: '#fff',
              fontSize: 20,
              fontWeight: 700,
              cursor: k === '' ? 'default' : 'pointer',
            }}
          >
            {k}
          </button>
        ))}
      </div>
      <div style={{ textAlign: 'center', fontSize: 11, color: '#5C7A99', marginTop: 20 }}>Demo PIN: 1234</div>
    </div>
  );
}

function OfficialDashboardScreen({
  S,
  globalInStock,
  setGlobalInStock,
  slotCapacities,
  setSlotCapacities,
  gssOverrides,
  setGssOverrides,
  verificationLog,
  onBack,
}) {
  const [selectedGss, setSelectedGss] = useState(MOCK_EXCEL_GSS_STOCK[0].gss);
  const stockNow = gssOverrides[selectedGss] !== undefined
    ? gssOverrides[selectedGss]
    : (findStockByGss(selectedGss) || {}).stock || 0;

  const totalBooked = verificationLog.length + 3;

  return (
    <div style={styles.screen}>
      <BackBar onBack={onBack} label={S.back} />
      <h2 style={styles.h2}>{S.officialLoginTitle}</h2>

      {/* Section A: Stock Override */}
      <SectionCard title={S.stockOverride}>
        <select value={selectedGss} onChange={(e) => setSelectedGss(e.target.value)} style={styles.select}>
          {MOCK_EXCEL_GSS_STOCK.map((g) => (
            <option key={g.gss} value={g.gss}>{g.gss} — {g.branch}</option>
          ))}
        </select>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: 12 }}>
          <span style={{ fontSize: 14 }}>{S.liveStock}: <strong>{stockNow}</strong></span>
          <div style={{ display: 'flex', gap: 8 }}>
            <Stepper
              onMinus={() =>
                setGssOverrides((prev) => ({ ...prev, [selectedGss]: Math.max(0, stockNow - 50) }))
              }
              onPlus={() =>
                setGssOverrides((prev) => ({ ...prev, [selectedGss]: stockNow + 50 }))
              }
            />
          </div>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', marginTop: 14, gap: 10 }}>
          <ToggleSwitch checked={globalInStock} onChange={setGlobalInStock} />
          <span style={{ fontSize: 13 }}>{globalInStock ? S.inStock : S.outOfStock} (global app flag)</span>
        </div>
      </SectionCard>

      {/* Section B: Slot Capacity */}
      <SectionCard title={S.slotCapacity}>
        {SLOT_LABELS.map((label, i) => (
          <div key={i} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '6px 0' }}>
            <span style={{ fontSize: 14 }}>{label}</span>
            <Stepper
              value={slotCapacities[i]}
              onMinus={() =>
                setSlotCapacities((prev) => prev.map((v, idx) => (idx === i ? Math.max(1, v - 1) : v)))
              }
              onPlus={() =>
                setSlotCapacities((prev) => prev.map((v, idx) => (idx === i ? Math.min(50, v + 1) : v)))
              }
            />
          </div>
        ))}
      </SectionCard>

      {/* Section C: Verification Log */}
      <SectionCard title={`${S.verificationLog} (${S.totalBooked}: ${totalBooked})`}>
        <div style={{ maxHeight: 240, overflowY: 'auto' }}>
          {verificationLog.length === 0 && (
            <div style={{ fontSize: 13, color: '#999', padding: 8 }}>No entries yet.</div>
          )}
          {[...verificationLog].reverse().map((entry, i) => (
            <div key={i} style={{ display: 'flex', justifyContent: 'space-between', padding: '8px 0', borderBottom: '1px solid #eee' }}>
              <div>
                <div style={{ fontWeight: 700, fontSize: 13 }}>{entry.tokenNo}</div>
                <div style={{ fontSize: 12, color: '#777' }}>{entry.farmerName}</div>
              </div>
              <div style={{ textAlign: 'right' }}>
                <div style={{ fontSize: 12, fontWeight: 700 }}>{entry.sacks} {S.sacks}</div>
                <div style={{ fontSize: 11, color: '#999' }}>{entry.time}</div>
              </div>
            </div>
          ))}
        </div>
      </SectionCard>
    </div>
  );
}

function SectionCard({ title, children }) {
  return (
    <div style={{ border: '1px solid #E0DDD4', borderRadius: 12, padding: 16, marginBottom: 16 }}>
      <div style={{ fontWeight: 800, fontSize: 14, marginBottom: 10, color: '#1565A8' }}>{title}</div>
      {children}
    </div>
  );
}

function Stepper({ value, onMinus, onPlus }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
      <button onClick={onMinus} style={styles.stepBtn}>−</button>
      {value !== undefined && <span style={{ width: 28, textAlign: 'center', fontWeight: 700 }}>{value}</span>}
      <button onClick={onPlus} style={styles.stepBtn}>+</button>
    </div>
  );
}

function ToggleSwitch({ checked, onChange }) {
  return (
    <div
      onClick={() => onChange(!checked)}
      style={{
        width: 46,
        height: 26,
        borderRadius: 13,
        background: checked ? '#2D7A3A' : '#ccc',
        position: 'relative',
        cursor: 'pointer',
        transition: 'background 0.2s',
      }}
    >
      <div
        style={{
          width: 22,
          height: 22,
          borderRadius: '50%',
          background: '#fff',
          position: 'absolute',
          top: 2,
          left: checked ? 22 : 2,
          transition: 'left 0.2s',
          boxShadow: '0 1px 3px rgba(0,0,0,0.3)',
        }}
      />
    </div>
  );
}

function BackBar({ onBack, label }) {
  return (
    <div onClick={onBack} style={{ color: '#1565A8', fontSize: 14, fontWeight: 600, marginBottom: 18, cursor: 'pointer' }}>
      {label}
    </div>
  );
}
// ---------- 5. APP SHELL ----------

const styles = {
  screen: {
    maxWidth: 420,
    margin: '0 auto',
    padding: '20px 18px 40px',
    fontFamily: "'Segoe UI', Roboto, Arial, sans-serif",
    minHeight: '100vh',
    background: '#FAFAF7',
  },
  h2: { fontSize: 19, fontWeight: 800, marginBottom: 18, color: '#1a1a1a' },
  langButton: {
    display: 'flex',
    alignItems: 'center',
    width: '100%',
    padding: '18px 20px',
    borderRadius: 14,
    border: '2px solid #E0DDD4',
    marginBottom: 14,
    cursor: 'pointer',
    minHeight: 60,
  },
  roleCard: {
    display: 'flex',
    alignItems: 'center',
    width: '100%',
    padding: '20px 18px',
    borderRadius: 14,
    border: '2px solid',
    marginBottom: 14,
    cursor: 'pointer',
  },
  label: { display: 'block', fontSize: 13, fontWeight: 700, color: '#555', marginBottom: 6, marginTop: 14 },
  input: {
    width: '100%',
    padding: '14px 14px',
    fontSize: 18,
    borderRadius: 10,
    border: '1px solid #ccc',
    boxSizing: 'border-box',
    letterSpacing: 1,
  },
  select: {
    width: '100%',
    padding: '12px 14px',
    fontSize: 15,
    borderRadius: 10,
    border: '1px solid #ccc',
    boxSizing: 'border-box',
    background: '#fff',
  },
  primaryBtn: {
    width: '100%',
    padding: '15px 0',
    marginTop: 18,
    borderRadius: 12,
    border: 'none',
    background: '#2D7A3A',
    color: '#fff',
    fontSize: 16,
    fontWeight: 700,
    cursor: 'pointer',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
  },
  errorText: { color: '#C0392B', fontSize: 13, marginTop: 6, fontWeight: 600 },
  outOfStockBanner: {
    marginTop: 18,
    padding: '14px 0',
    textAlign: 'center',
    background: '#FDEDEC',
    border: '2px solid #C0392B',
    borderRadius: 12,
    color: '#C0392B',
    fontWeight: 800,
    fontSize: 15,
  },
  stepBtn: {
    width: 30,
    height: 30,
    borderRadius: 8,
    border: '1px solid #ccc',
    background: '#fff',
    fontSize: 18,
    fontWeight: 700,
    cursor: 'pointer',
  },
function SplashScreen({ onFinish }) {
  useEffect(() => {
    const timer = setTimeout(() => {
      onFinish();
    }, 2000);
    return () => clearTimeout(timer);
  }, [onFinish]);

  return (
    <div style={{
      display: 'flex',
      flexDirection: 'column',
      justifyContent: 'center',
      alignItems: 'center',
      height: '100%',
      width: '100%',
      backgroundColor: '#0bb55e',
      position: 'absolute',
      top: 0,
      left: 0,
      zIndex: 9999,
    }}>
      <style>{`
        @keyframes splash-pulse {
          0%, 100% { transform: scale(1); }
          50% { transform: scale(1.08); }
        }
        @keyframes splash-sway {
          0%, 100% { transform: rotate(0deg); }
          50% { transform: rotate(8deg); }
        }
        .splash-pulse { animation: splash-pulse 2s infinite ease-in-out; }
        .splash-sway { animation: splash-sway 2.5s infinite ease-in-out; }
      `}</style>
      <div className="splash-pulse" style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
        <div style={{
          width: 96,
          height: 96,
          backgroundColor: 'white',
          borderRadius: 24,
          display: 'flex',
          justifyContent: 'center',
          alignItems: 'center',
          marginBottom: 24,
          boxShadow: '0 10px 25px rgba(0,0,0,0.15)',
        }}>
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none" className="splash-sway" style={{ width: 64, height: 64 }}>
            <path d="M32 4C18 16 10 32 10 44C10 52 16 58 24 60C26 60.5 28 60.5 30 60" stroke="#0bb55e" strokeWidth="3" strokeLinecap="round"/>
            <path d="M32 4C46 16 54 32 54 44C54 52 48 58 40 60C38 60.5 36 60.5 34 60" stroke="#0bb55e" strokeWidth="3" strokeLinecap="round"/>
            <path d="M32 15C32 15 22 28 22 38C22 46 26.5 50 32 50C37.5 50 42 46 42 38C42 28 32 15 32 15Z" fill="#10b981"/>
            <path d="M32 20V46" stroke="white" strokeWidth="2" strokeLinecap="round"/>
            <path d="M32 30C34 28 38 28 38 28" stroke="white" stroke-width="2" strokeLinecap="round"/>
            <path d="M32 36C30 34 26 34 26 34" stroke="white" stroke-width="2" strokeLinecap="round"/>
          </svg>
        </div>
        <h1 style={{ color: '#fff', fontSize: 36, fontWeight: 800, letterSpacing: 2, margin: 0, fontFamily: 'sans-serif' }}>FasalSetu</h1>
        <p style={{ color: 'rgba(255, 255, 255, 0.75)', fontSize: 13, fontWeight: 600, marginTop: 8, fontFamily: 'sans-serif' }}>Securing Indian Agriculture</p>
      </div>
      
      <div style={{
        width: 192,
        height: 6,
        backgroundColor: '#076936',
        borderRadius: 3,
        marginTop: 48,
        overflow: 'hidden',
        position: 'relative'
      }}>
        <div style={{
          height: '100%',
          width: '33%',
          backgroundColor: 'white',
          borderRadius: 3,
          position: 'absolute',
          left: 0,
          animation: 'splash-loading 1.5s infinite ease-in-out'
        }} />
        <style>{`
          @keyframes splash-loading {
            0% { left: -33%; width: 33%; }
            50% { left: 40%; width: 40%; }
            100% { left: 100%; width: 33%; }
          }
        `}</style>
      </div>
    </div>
  );
}

export default function KisanSeva() {
  const [screen, setScreen] = useState('splash');
  const [lang, setLang] = useState(null);

  const [farmer, setFarmer] = useState(null);

  const [globalInStock, setGlobalInStock] = useState(true);
  const [isBooked, setIsBooked] = useState(false);
  const [bookingDetails, setBookingDetails] = useState(null);
  const [isFulfilled, setIsFulfilled] = useState(false);
  const [pendingGssBooking, setPendingGssBooking] = useState(null);

  const [slotCapacities, setSlotCapacities] = useState([...DEFAULT_CAPACITIES]);
  const [gssOverrides, setGssOverrides] = useState({});
  const [verificationLog, setVerificationLog] = useState([]);

  const S = STRINGS[lang || 'en'];

  const handleFulfill = () => {
    setIsFulfilled(true);
    if (farmer && bookingDetails) {
      setVerificationLog((prev) => [
        ...prev,
        {
          tokenNo: deriveTokenNo(farmer.farmerId),
          farmerName: farmer.name,
          sacks: bookingDetails.allowedBags,
          time: new Date().toLocaleTimeString('en-IN'),
        },
      ]);
    }
  };

  let body = null;

  if (screen === 'splash') {
    body = <SplashScreen onFinish={() => setScreen('language')} />;
  } else if (screen === 'language') {
    body = <LanguageScreen onSelect={(code) => { setLang(code); setScreen('role'); }} />;
  } else if (screen === 'role') {

    body = (
      <RoleScreen
        S={S}
        onBack={() => setScreen('language')}
        onSelect={(role) => setScreen(role === 'farmer' ? 'login' : 'officialLogin')}
      />
    );
  } else if (screen === 'login') {
    body = (
      <LoginScreen
        S={S}
        onBack={() => setScreen('role')}
        onVerified={(f) => {
          setFarmer(f);
          setScreen('dashboard');
        }}
      />
    );
  } else if (screen === 'dashboard') {
    body = (
      <DashboardScreen
        S={S}
        farmer={farmer}
        isBooked={isBooked}
        bookingDetails={bookingDetails}
        isFulfilled={isFulfilled}
        onBookSlot={() => setScreen('gssSelection')}
        onViewToken={() => setScreen('token')}
      />
    );
  } else if (screen === 'gssSelection') {
    body = (
      <GssSelectionScreen
        S={S}
        farmer={farmer}
        slotCapacities={slotCapacities}
        gssOverrides={gssOverrides}
        onBack={() => setScreen('dashboard')}
        onConfirm={(gssBooking) => {
          setPendingGssBooking(gssBooking);
          setScreen('slotSelection');
        }}
      />
    );
  } else if (screen === 'slotSelection') {
    body = (
      <SlotSelectionScreen
        S={S}
        slotCapacities={slotCapacities}
        gssBooking={pendingGssBooking}
        onBack={() => setScreen('gssSelection')}
        onConfirmed={(details) => {
          setBookingDetails(details);
          setIsBooked(true);
          setScreen('dashboard');
        }}
      />
    );
  } else if (screen === 'token') {
    body = (
      <TokenScreen
        S={S}
        farmer={farmer}
        bookingDetails={bookingDetails}
        isFulfilled={isFulfilled}
        onBack={() => setScreen('dashboard')}
      />
    );
  } else if (screen === 'officialLogin') {
    body = (
      <OfficialLoginScreen
        S={S}
        onBack={() => setScreen('role')}
        onVerified={() => setScreen('officialDashboard')}
      />
    );
  } else if (screen === 'officialDashboard') {
    body = (
      <OfficialDashboardScreen
        S={S}
        globalInStock={globalInStock}
        setGlobalInStock={setGlobalInStock}
        slotCapacities={slotCapacities}
        setSlotCapacities={setSlotCapacities}
        gssOverrides={gssOverrides}
        setGssOverrides={setGssOverrides}
        verificationLog={verificationLog}
        onBack={() => setScreen('role')}
      />
    );
  }

  return (
    <div>
      {body}
      {/* Dev Preview Toggle — visible only in this demo build */}
      {screen === 'dashboard' && farmer && (
        <div
          style={{
            maxWidth: 420,
            margin: '0 auto',
            border: '1px dashed #E07A00',
            borderRadius: 10,
            padding: 12,
            background: '#FFF8E1',
            fontSize: 12,
          }}
        >
          <div style={{ fontWeight: 700, marginBottom: 6 }}>Dev Preview Toggle</div>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <button onClick={() => setIsBooked(false)} style={devBtn}>Reset Booking</button>
            <button onClick={() => setIsFulfilled(false)} style={devBtn}>Reset Fulfillment</button>
            <button onClick={handleFulfill} disabled={!isBooked} style={devBtn}>Simulate Official Scan</button>
          </div>
        </div>
      )}
    </div>
  );
}

const devBtn = {
  padding: '6px 10px',
  borderRadius: 8,
  border: '1px solid #E07A00',
  background: '#fff',
  fontSize: 11,
  cursor: 'pointer',
};
