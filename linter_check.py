import os

def check_trailing_spaces(file_path):
    with open(file_path, 'r') as file:
        for line_no, line in enumerate(file, start=1):
            if line.endswith(' \n') or line.endswith(' \r\n'):
                print(f"Trailing space found at line {line_no}")
            elif line.isspace() and line != '\n':
                print(f"Empty line found at line {line_no}")

def replace_empty_lines_n_trailing_space(file_path):
    with open(file_path, 'r') as file, open(new_file_with_fix, 'w') as new_file:
        for line_no, line in enumerate(file, start=1):
            if line.isspace() and line != '\n':
                print(f"{line_no} : {line}")
                new_file.write('\n')
            elif line.endswith(' \n') or line.endswith(' \r\n'):
                print(f"{line_no} : {line}")
                new_file.write(line.rstrip() + '\n')
            else:
                new_file.write(line)


if __name__ == '__main__':
    directory_path = '/Users/ckuma2/SourceTree/test_fw_support/regression_suite_local_CK_WorkSpace/local_copy/py_files_final_fixes_linter_checked/'
    # Get all file names in the given path
    file_names = os.listdir(directory_path)
    for file_name in file_names:
        file_to_check = os.path.join(directory_path, file_name)
        if os.path.isfile(file_to_check):  # Ensure it's a file
            print(f"Processing file: {file_to_check}")
            new_file_with_fix = os.path.join(os.path.dirname(file_to_check), f"{os.path.splitext(os.path.basename(file_to_check))[0]}_new{os.path.splitext(os.path.basename(file_to_check))[1]}")

            # Replace 'your_file_path' with the actual path of your file
            check_trailing_spaces(file_to_check)

            # Replace 'your_file_path' with the actual path of your file
            replace_empty_lines_n_trailing_space(file_to_check)
