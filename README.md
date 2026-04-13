# CISC121-Simpson-Sean-FinalProject
## Chosen Problem: 
For this project, I chose to create an NFL Virtual Team Builder. The purpose of the app is to help users prepare for the next fantasy football season by evaluating the quality of their draft picks using real NFL player statistics from last season. The user will build a small fantasy team by selecting players for each position. After the team is created, the app will compare each selected player to others at the same position and display a sorted list of best picks to worst, also including grades based on their performance.

## Chosen Algorithm: 
For the sorting algorithm, I chose Merge Sort because it is efficient and more suited for visualization. It organizes the user’s selected picks from the best value to the lowest value by dividing the list into smaller groups and then merging them back together in sorted order. This step by step approach makes it easy for the user to follow how the picks are being compared and arranged.

## Assumptions/Preconditions: 
The biggest and most important assumption is that each selected player can be assigned a numeric value based on their performance from last season. This value is used to determine how strong each pick is. Another important assumption is that players should be evaluated primarily within their own position group. For example, a quarterback touchdown is much more common than a wide receiver touchdown, so comparing players across different positions using the same standard would ruin the rankings. Instead, each player is judged within their subgroups to ensure a more accurate evaluation. Furthermore, a very important precondition for the app is that player data must be successfully loaded before any calculations or sorting can take place. If the dataset is not available, the app cannot generate scores, rankings, or have any functionality. To check this, the app will first attempt to load the data when it starts. If the data fails to load, the app will display an error message and disable the sorting feature until the issue is resolved. Another precondition is that the user must select one player for each required position before running the sort, since the algorithm depends on having a complete set of picks to evaluate. The app will check that all required positions (QB, RB, WR, TE) have been filled before allowing the user to proceed. If any position is missing, the app will display a clear message indicating which selections are incomplete and prevent the sorting process from starting until all inputs are valid.

## Simulation Process:
During the simulation, the user will first see their original unsorted picks. Then, as Merge Sort runs, the app will highlight which picks are being split, compared, and merged. At the end, the user will see a final sorted list from best pick to worst pick, along with a letter grade for each pick and an overall average grade for the full team. 

## Problem Breakdown & Computational Thinking:
### Decomposition: Load NFL data → filter by position → User makes team → calculate scores → Merge sort best to worst picks → Display results 
### Pattern Recognition: Every player the user picks follows the same process, score → rank → grade.
### Abstraction: hide the complete dataset and non-important algorithmic operations. Show names, position, score, grade, and important sorting steps. 
### Algorithmic Design: 
#### Input: user selects players manually or randomly
#### Process: Calculate scores, assign grades, merge sort 
#### Output: Sorted picks(best to worst) + individual grades + overall team grade
### Flowchart: 
<img width="518" height="615" alt="Screenshot 2026-04-13 at 4 09 00 PM" src="https://github.com/user-attachments/assets/41a6a03b-1936-4bdb-8477-e9cccf4d4f7e" />


## screenshot of at least one run:

## Steps to Run (local) + requirements.txt
## Hugging Face Link
## Testing (what you tried + edge cases)
## Author & Acknowledgment (sources + AI use, if any)
